# ZonedDateTime and Local Calendar Rules in Java

**Topic:** Java 8 → Time Zones → ZonedDateTime and local calendar rules.

**java.time.ZonedDateTime** represents a **local date and time accompanied by a region time zone (ZoneId)**, along with the **valid UTC offset at that point in time**. Thanks to time-zone rules, a ZonedDateTime can be converted into an **Instant**, while still preserving the local calendar information needed for appointments, opening hours, work sessions, and events occurring in civil time.

Example in Vietnam:

~~~text
2026-01-02T09:30+07:00[Asia/Ho_Chi_Minh]
│          │     │      └── ZoneId: region with historical rules
│          │     └───────── Effective offset at this point in time
│          └─────────────── Local time
└────────────────────────── Local date in ISO calendar
~~~

The same point in time can be displayed as **03:30 in Paris** on January 2, 2026; different wall-clock times, but the same Instant. The deeper point to grasp is: **not every local date-time maps to exactly one Instant**. When a zone changes its offset (daylight saving transitions, policy changes), a local time may **not exist (gap)** or may **occur twice (overlap)**.

**ZonedDateTime has been part of java.time since Java 8 and is still used in modern Java.** The standalone examples are written for **Java 17+**. The knowledge below is based on the current Java specification and does not use legacy date/time APIs as the default solution.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **LocalDateTime**, **ZoneId**, **ZoneOffset**, **ZonedDateTime**, **OffsetDateTime**, and **Instant**.
2. Create a ZonedDateTime from a local date-time or an Instant; read **getZone()**, **getOffset()**, and **toInstant()**.
3. Explain the three states of **ZoneRules.getValidOffsets(localDateTime)**: having **one**, **zero**, or **two offsets**.
4. Understand the default behavior of **atZone(...)** and **ZonedDateTime.of(...)** when encountering gaps/overlaps, and know how to choose an offset or reject ambiguous data.
5. Compare **withZoneSameInstant(...)** and **withZoneSameLocal(...)**; avoid accidentally shifting an event's point in time.
6. Distinguish calendar arithmetic (**plusDays/plusMonths**) on local calendars from timeline arithmetic (**plusHours/Duration**).
7. Use **Clock.fixed(...)** for testing, **DateTimeFormatter** for parsing/formatting, and Instant for event timestamps.
8. Design time-zone-aware appointment data, understand timezone rule changes, and avoid using a fixed offset in place of a region.
9. Identify bugs related to DST, repeated times, missing times, sorting, comparison, serialization, and storage.

## 2. What does ZonedDateTime consist of?

In the model, ZonedDateTime combines:

- **LocalDateTime:** local date-time in the ISO calendar, e.g., **2026-01-02T09:30**.
- **ZoneId:** region name with time-zone rules, e.g., **Asia/Ho_Chi_Minh**, **Europe/Paris**, or **America/New_York**.
- **ZoneOffset:** specific UTC offset in effect at that date and time, e.g., **+07:00** or **-05:00**.

In ZonedDateTime, **the offset plays the role of pinpointing the Instant**, especially when a LocalDateTime occurs twice during an overlap. ZoneId also provides information for future calendar calculations and region rules.

### 2.1. Comparing java.time types

| Java Type | Has date? | Has time? | Has region ZoneId? | Identifies one Instant? |
|---|---|---|---|---|
| **LocalDate** | Yes | No | No | No |
| **LocalTime** | No | Yes | No | No |
| **LocalDateTime** | Yes | Yes | No | **No**, without offset/zone |
| **OffsetDateTime** | Yes | Yes | No, only offset | **Yes** |
| **ZonedDateTime** | Yes | Yes | **Yes** | **Yes** |
| **Instant** | Does not store local date/time fields | No | No | **Is itself** a point on the timeline |

**Usage examples:**

- **Date of birth:** LocalDate, do not attach a time zone arbitrarily.
- **Opening time 09:00 daily:** LocalTime, paired with a separate store-level zone.
- **Meeting at 09:00 in Paris:** LocalDateTime/LocalTime and ZoneId, with DST handling rules.
- **Order creation timestamp:** Instant, independent of the viewer's time zone.
- **Date-time of an event in Tokyo:** ZonedDateTime, when both local calendar and Instant conversion are needed.
- **Timestamp with offset from an external system:** OffsetDateTime if only an offset is provided and no timezone region is present.

### 2.2. ZoneId differs from ZoneOffset

**ZoneOffset** is a fixed offset such as **+07:00** or **-04:00**. A region **ZoneId** such as **America/New_York** is an identifier linked to offset rules across history and the future.

~~~text
ZoneOffset.ofHours(7)              -> +07:00 (fixed offset)
ZoneId.of("Asia/Ho_Chi_Minh")     -> region with timezone rules
ZoneId.of("America/New_York")     -> region with DST in many years
~~~

**Do not replace a region name with an offset** just because they currently have the same offset. For example, New York can be **-05:00** in winter and **-04:00** in summer. If scheduling future events by New York local time, storing only **-05:00** loses the automatic offset-switching rule.

**ZoneId.of("UTC")** or **ZoneOffset.UTC** is appropriate when the business logic genuinely uses UTC; do not assume every appointment in the world is in UTC.

## 3. Creating ZonedDateTime and reading its fields

Basic ways to create one:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime a = ZonedDateTime.of(
        2026, 1, 2, 9, 30, 0, 0, zone);

ZonedDateTime b = LocalDateTime.of(
        2026, 1, 2, 9, 30).atZone(zone);

Instant event = Instant.parse(
        "2026-01-02T02:30:00Z");

ZonedDateTime c = event.atZone(zone);
~~~

This is an **illustrative snippet**, requiring `import java.time.*;` in a valid program. Given the example's data and time-zone rules, **a**, **b**, and **c** all represent the same date-time and the same Instant.

Methods to know:

| API | Result | Meaning |
|---|---|---|
| **ZonedDateTime.of(localDateTime, zone)** | ZonedDateTime | Resolves local date-time per zone rules |
| **localDateTime.atZone(zone)** | ZonedDateTime | Convenient shorthand with the same default resolution policy |
| **instant.atZone(zone)** | ZonedDateTime | Views a known Instant in a region time zone |
| **ZonedDateTime.ofInstant(instant, zone)** | ZonedDateTime | Creates from a timeline point and a zone |
| **zdt.getZone()** | ZoneId | Time-zone region |
| **zdt.getOffset()** | ZoneOffset | Specific offset currently in use |
| **zdt.toLocalDateTime()** | LocalDateTime | Local date and time, dropping zone/offset |
| **zdt.toLocalDate()** | LocalDate | Local date |
| **zdt.toLocalTime()** | LocalTime | Local time |
| **zdt.toInstant()** | Instant | Absolute point on the timeline |

**Common pitfall:** **toLocalDateTime()** projects data from ZonedDateTime to a date-time **without a zone**. If you only store the LocalDateTime result and discard ZoneId and offset, you may later be unable to accurately recover the Instant during DST overlaps.

### 3.1. Complete program: creating and converting time zones

Save as **ZonedDateTimeBasicsDemo.java**:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class ZonedDateTimeBasicsDemo {
    public static void main(String[] args) {
        ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
        ZoneId paris = ZoneId.of("Europe/Paris");

        ZonedDateTime appointment = ZonedDateTime.of(
                2026, 1, 2, 9, 30, 0, 0, vietnam);

        Instant instant = appointment.toInstant();

        System.out.println("appointment=" + appointment);
        System.out.println("date=" + appointment.toLocalDate());
        System.out.println("time=" + appointment.toLocalTime());
        System.out.println("zone=" + appointment.getZone());
        System.out.println("offset=" + appointment.getOffset());
        System.out.println("instant=" + instant);

        ZonedDateTime parisView =
                appointment.withZoneSameInstant(paris);

        System.out.println("parisSameInstant=" + parisView);
        System.out.println("samePoint="
                + instant.equals(parisView.toInstant()));
    }
}
~~~

~~~bash
javac -encoding UTF-8 ZonedDateTimeBasicsDemo.java
java ZonedDateTimeBasicsDemo
~~~

**Stdout:**

~~~text
appointment=2026-01-02T09:30+07:00[Asia/Ho_Chi_Minh]
date=2026-01-02
time=09:30
zone=Asia/Ho_Chi_Minh
offset=+07:00
instant=2026-01-02T02:30:00Z
parisSameInstant=2026-01-02T03:30+01:00[Europe/Paris]
samePoint=true
~~~

**Interpretation:** The same event in Vietnam at 09:30 corresponds to 03:30 in Paris during winter. The Instant value does not change, because **withZoneSameInstant** only changes the display view of **the same point on the timeline**.

## 4. Time-zone rules: why can a local time be non-unique?

**ZoneId.getRules()** returns a **ZoneRules** containing the region's offset rules. Converting from **Instant → local time** is straightforward: at an Instant there is one valid offset for the zone.

However, going from **LocalDateTime → Instant** can be complex:

~~~text
LocalDateTime + ZoneId
         │
         ▼
ZoneRules.getValidOffsets(localDateTime)
         │
         ├── 1 offset → NORMAL: local time occurs once
         │
         ├── 0 offset → GAP: local time does not exist
         │
         └── 2 offsets → OVERLAP: local time occurs twice
~~~

**Gap:** clocks spring forward, skipping e.g. 02:00–02:59. In that interval **there is no valid Instant** corresponding to the entered local time.

**Overlap:** clocks fall back, e.g., 01:00–01:59 occurs twice. The same **2024-11-03T01:30 in New York** can correspond to **two Instants 1 hour apart**.

**Normal:** most days of the year have only one valid offset.

### 4.1. Why can't the API just use the current offset?

The offset can change by **date and region**. If the system is currently in January but you schedule a meeting for July in New York, January's offset is insufficient to interpret July's schedule.

**Do not arbitrarily use ZoneId.systemDefault() for customer times** when business logic knows the user is in another region. The default ZoneId of the machine running the application is not necessarily the event's ZoneId.

**Use the business-provided region ZoneId** and the JDK's current time-zone rules.

## 5. GAP: non-existent local time

On **March 10, 2024**, New York transitioned from standard time **-05:00** to daylight time **-04:00**. Clocks jumped from around **01:59:59** to **03:00:00**. Hence the local time:

~~~text
2024-03-10 02:30 in America/New_York
~~~

**does not exist** according to that day's region rules.

Per ZonedDateTime's contract, when creating from a LocalDateTime in a gap, the default resolution **pushes the local date-time forward by the gap duration**. With a one-hour gap:

~~~text
Input:     2024-03-10T02:30
Zone:      America/New_York
Result:    2024-03-10T03:30-04:00[America/New_York]
~~~

This is the API's default policy; **it does not mean your business rules necessarily want to automatically reschedule appointments**.

### 5.1. Complete example: detecting and resolving a gap

Save as **ZonedDateTimeGapDemo.java**:

~~~java
import java.time.DateTimeException;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.zone.ZoneRules;

public class ZonedDateTimeGapDemo {
    public static void main(String[] args) {
        ZoneId newYork = ZoneId.of("America/New_York");

        LocalDateTime missing =
                LocalDateTime.of(2024, 3, 10, 2, 30);

        ZoneRules rules = newYork.getRules();

        System.out.println("validOffsets="
                + rules.getValidOffsets(missing));

        System.out.println("isGap="
                + rules.getTransition(missing).isGap());

        ZonedDateTime resolved = missing.atZone(newYork);
        System.out.println("resolved=" + resolved);

        try {
            ZonedDateTime.ofStrict(
                    missing,
                    ZoneOffset.ofHours(-5),
                    newYork);
        } catch (DateTimeException exception) {
            System.out.println("strict=DateTimeException");
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 ZonedDateTimeGapDemo.java
java ZonedDateTimeGapDemo
~~~

**Stdout:**

~~~text
validOffsets=[]
isGap=true
resolved=2024-03-10T03:30-04:00[America/New_York]
strict=DateTimeException
~~~

**Explanation:**

- **getValidOffsets(...)** returns an empty list because **02:30 is invalid** in that zone on that day.
- **getTransition(...).isGap()** is true; only call **getTransition(...).isGap()** after confirming you are at a transition point, because `getTransition` can return **null** in normal cases.
- **missing.atZone(newYork)** uses default resolution: shifts forward to **03:30**.
- **ZonedDateTime.ofStrict(...)** requires the provided offset to be valid for that exact date-time/zone. Because a gap has no valid offset, it throws **DateTimeException**.

### 5.2. Should you shift the time automatically or reject the booking?

Depends on business requirements:

- **Low-strictness reminders:** may accept the policy of shifting to the nearest valid time, but should clearly notify if the user's entered time changed.
- **Ticket booking, room booking, financial transactions, appointment forms:** should detect the gap and ask the user to choose another time or apply a published business policy.
- **Automation running daily at 02:30:** must decide what happens on a day when 02:30 does not exist: skip the run, run at 03:00, run at 03:30, or another rule.

**Do not assume every day has 24 full local hours**; regions can change offsets due to DST or administrative regulations.

## 6. OVERLAP: one local time with two Instants

On **November 3, 2024**, New York fell back from offset **-04:00** to **-05:00**. Therefore **01:30** occurred **twice**:

~~~text
2024-11-03T01:30-04:00[America/New_York]
     ↳ Instant: 2024-11-03T05:30:00Z

2024-11-03T01:30-05:00[America/New_York]
     ↳ Instant: 2024-11-03T06:30:00Z
~~~

Same LocalDateTime, same ZoneId, **but two Instants one hour apart**.

Per the contract for creating ZonedDateTime from LocalDateTime:

- When there is **no prior offset** and no preferred choice, the **earlier offset** of the overlap is usually chosen (typically the summer offset).
- When **converting/adjusting from an existing ZonedDateTime**, the **previous offset** may be retained if still valid. Only if it cannot be kept is the earlier offset used.
- **withEarlierOffsetAtOverlap()** and **withLaterOffsetAtOverlap()** allow explicit selection of either branch.
- **ofStrict(localDateTime, offset, zone)** selects the specified offset while also checking its validity.

### 6.1. Complete example: two ways to resolve an overlap

Save as **ZonedDateTimeOverlapDemo.java**:

~~~java
import java.time.Duration;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

public class ZonedDateTimeOverlapDemo {
    public static void main(String[] args) {
        ZoneId newYork = ZoneId.of("America/New_York");

        LocalDateTime repeated =
                LocalDateTime.of(2024, 11, 3, 1, 30);

        List<ZoneOffset> offsets =
                newYork.getRules().getValidOffsets(repeated);

        System.out.println("validOffsets=" + offsets);

        ZonedDateTime normalChoice =
                repeated.atZone(newYork);

        ZonedDateTime earlier =
                normalChoice.withEarlierOffsetAtOverlap();

        ZonedDateTime later =
                normalChoice.withLaterOffsetAtOverlap();

        System.out.println("earlier=" + earlier);
        System.out.println("later=" + later);
        System.out.println("earlierInstant="
                + earlier.toInstant());
        System.out.println("laterInstant="
                + later.toInstant());

        long hoursBetween = Duration.between(
                earlier.toInstant(),
                later.toInstant()).toHours();

        System.out.println("hoursBetween=" + hoursBetween);

        ZonedDateTime strictLater =
                ZonedDateTime.ofStrict(
                        repeated,
                        ZoneOffset.ofHours(-5),
                        newYork);

        System.out.println("strictLater=" + strictLater);
    }
}
~~~

~~~bash
javac -encoding UTF-8 ZonedDateTimeOverlapDemo.java
java ZonedDateTimeOverlapDemo
~~~

**Stdout:**

~~~text
validOffsets=[-04:00, -05:00]
earlier=2024-11-03T01:30-04:00[America/New_York]
later=2024-11-03T01:30-05:00[America/New_York]
earlierInstant=2024-11-03T05:30:00Z
laterInstant=2024-11-03T06:30:00Z
hoursBetween=1
strictLater=2024-11-03T01:30-05:00[America/New_York]
~~~

**Interpretation:** If a user enters only **2024-11-03 01:30** in New York, the system **does not yet know whether they want the first or second 01:30**. You can ask them to pick an offset or define a policy, rather than silently treating the local time as a unique timestamp.

**withEarlierOffsetAtOverlap/withLaterOffsetAtOverlap** return new objects; ZonedDateTime is immutable.

### 6.2. ofStrict and getValidOffsets

**ZonedDateTime.ofStrict(local, offset, zone)** is used when the application already has a user-selected offset or one supplied by a data source. The API checks that the offset is genuinely valid per ZoneRules. It helps prevent incorrectly reconstructing an Instant from a date-time and offset pair that does not match the region.

**Do not call ofStrict with an offset that is "valid today"** and apply it to every date. Always compute valid offsets at the **specific date and time**.

### 6.3. ofLocal with preferredOffset

For situations where you want to prefer an offset while allowing fallback under normal rules, **ZonedDateTime.ofLocal(localDateTime, zone, preferredOffset)** is the appropriate API. If `preferredOffset` is valid in an overlap, it is chosen; otherwise, the API picks an offset according to normal resolution rules.

**Difference:** **ofStrict** **rejects an invalid offset**, whereas **ofLocal** can fall back automatically under default rules. Choose the API according to your data requirements.

## 7. ZoneRules: checking before scheduling

**ZoneRules** answers questions that a plain LocalDateTime cannot:

~~~java
ZoneId zone = ZoneId.of("America/New_York");

List<ZoneOffset> validOffsets =
        zone.getRules().getValidOffsets(localDateTime);
~~~

This is an **illustrative snippet**, requiring imports for **ZoneId**, **ZoneOffset**, **LocalDateTime**, and **List**.

| validOffsets.size() | Meaning | Suggested handling |
|---|---|---|
| **1** | Valid, unambiguous local time | Can use **ofStrict** with the single offset |
| **0** | Gap: time does not exist | Reject, ask to edit, or shift time under an explicit policy |
| **2** | Overlap: time repeats | Ask to choose offset or apply earlier/later policy |
| Other | Not a typical case under the zone-rules model | Do not assume; check contract and data |

**ZoneRules.getOffset(LocalDateTime)** returns a "best-fit" offset, but during gaps/overlaps **there is no single right answer**. If an appointment requires exact resolution, use **getValidOffsets(...)** and **getTransition(...)**.

**getTransition(local)** returns transition details when `local` falls in a transition range. Do not assume this method always returns non-null.

### 7.1. Strict design example: rejecting missing or repeated times

A system may adopt the rule: **only accept a user-entered time if there is exactly one valid offset**. When encountering a gap or overlap, ask the user to re-select or provide an offset.

Save as **StrictLocalScheduleDemo.java**:

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

public class StrictLocalScheduleDemo {
    static ZonedDateTime resolveStrict(
            LocalDateTime local,
            ZoneId zone) {

        List<ZoneOffset> offsets =
                zone.getRules().getValidOffsets(local);

        if (offsets.size() != 1) {
            throw new IllegalArgumentException(
                    "invalidOrAmbiguous");
        }

        return ZonedDateTime.ofStrict(
                local,
                offsets.get(0),
                zone);
    }

    static String tryResolve(
            LocalDateTime local,
            ZoneId zone) {

        try {
            return resolveStrict(local, zone).toString();
        } catch (IllegalArgumentException exception) {
            return "REJECTED";
        }
    }

    public static void main(String[] args) {
        ZoneId newYork = ZoneId.of("America/New_York");

        System.out.println("normal="
                + tryResolve(
                        LocalDateTime.of(2024, 3, 11, 9, 0),
                        newYork));

        System.out.println("gap="
                + tryResolve(
                        LocalDateTime.of(2024, 3, 10, 2, 30),
                        newYork));

        System.out.println("overlap="
                + tryResolve(
                        LocalDateTime.of(2024, 11, 3, 1, 30),
                        newYork));
    }
}
~~~

~~~bash
javac -encoding UTF-8 StrictLocalScheduleDemo.java
java StrictLocalScheduleDemo
~~~

**Stdout:**

~~~text
normal=2024-03-11T09:00-04:00[America/New_York]
gap=REJECTED
overlap=REJECTED
~~~

**Explanation:** For the dates in the example, 09:00 on March 11 is a valid time. **02:30 on March 10** does not exist, and **01:30 on November 3** is repeated, so the example rejects both.

**This is an intentional application policy**, not a default requirement of ZonedDateTime. Another application might need to support overlaps by letting the user choose an offset and calling **ofStrict** with that offset.

## 8. withZoneSameInstant and withZoneSameLocal: two different problems

This is the most easily confused pair of APIs:

- **withZoneSameInstant(targetZone)**: keeps the **Instant** unchanged, changing the local time and offset display to the target zone.
- **withZoneSameLocal(targetZone)**: attempts to keep the **LocalDateTime** unchanged, interpreting it in the target zone; **the Instant usually changes**. If the time is invalid in the target zone, it may be adjusted under gap/overlap rules.

Starting example:

~~~text
2026-01-02T09:30+07:00[Asia/Ho_Chi_Minh]
Instant = 2026-01-02T02:30:00Z
~~~

Converting to Paris:

~~~text
withZoneSameInstant(Europe/Paris)
    2026-01-02T03:30+01:00[Europe/Paris]
    Instant remains 02:30Z.

withZoneSameLocal(Europe/Paris)
    2026-01-02T09:30+01:00[Europe/Paris]
    Instant becomes 08:30Z.
~~~

**Changing the display time zone for an event that already happened:** typically use **withZoneSameInstant**.

**Reinterpreting a local time as the time in another region:** use **withZoneSameLocal** when that is genuinely the intent, such as changing an appointment's zone while preserving the wall-clock time the user entered.

### 8.1. Complete program: preserve Instant or preserve LocalDateTime?

Save as **ZoneConversionDemo.java**:

~~~java
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class ZoneConversionDemo {
    public static void main(String[] args) {
        ZonedDateTime original = ZonedDateTime.of(
                2026, 1, 2, 9, 30, 0, 0,
                ZoneId.of("Asia/Ho_Chi_Minh"));

        ZoneId paris = ZoneId.of("Europe/Paris");

        ZonedDateTime sameInstant =
                original.withZoneSameInstant(paris);

        ZonedDateTime sameLocal =
                original.withZoneSameLocal(paris);

        System.out.println("original=" + original);
        System.out.println("sameInstant=" + sameInstant);
        System.out.println("sameLocal=" + sameLocal);

        System.out.println("instantPreserved="
                + original.toInstant()
                        .equals(sameInstant.toInstant()));

        System.out.println("instantAfterSameLocal="
                + original.toInstant()
                        .equals(sameLocal.toInstant()));
    }
}
~~~

~~~bash
javac -encoding UTF-8 ZoneConversionDemo.java
java ZoneConversionDemo
~~~

**Stdout:**

~~~text
original=2026-01-02T09:30+07:00[Asia/Ho_Chi_Minh]
sameInstant=2026-01-02T03:30+01:00[Europe/Paris]
sameLocal=2026-01-02T09:30+01:00[Europe/Paris]
instantPreserved=true
instantAfterSameLocal=false
~~~

**Do not use withZoneSameLocal when displaying logs to users in another location**; it can turn the event into a new point in time. The goal of displaying a timestamp is to keep **the same Instant**.

### 8.2. atZone from an Instant is always unambiguous

When the input is already an **Instant**, calling:

~~~java
ZonedDateTime visible =
        instant.atZone(ZoneId.of("Europe/Paris"));
~~~

is a view of an already-determined point in time in a zone; there is no need to choose between two Instants in an overlap. Only when going **LocalDateTime → ZonedDateTime** do you need to handle missing or repeated local date-times.

## 9. Calendar arithmetic and duration arithmetic: plusDays differs from plusHours

On ZonedDateTime there are two types of operations:

**Calendar date arithmetic (local timeline):**

- **plusYears**, **plusMonths**, **plusWeeks**, **plusDays**.
- Adjusts local date-time fields, then resolves the offset according to zone rules.
- Can produce an Instant difference that is not an exact multiple of 24 hours due to DST.

**Duration arithmetic (instant timeline):**

- **plusHours**, **plusMinutes**, **plusSeconds**, **plusNanos**.
- Adds elapsed duration on the timeline, then recalculates local time/offset.
- **plusHours(24)** corresponds to 24 real hours, not necessarily the same wall-clock time tomorrow.

### 9.1. DST example: one day later differs from 24 hours later

Save as **ZonedDateTimeArithmeticDemo.java**:

~~~java
import java.time.Duration;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class ZonedDateTimeArithmeticDemo {
    public static void main(String[] args) {
        ZoneId newYork = ZoneId.of("America/New_York");

        ZonedDateTime beforeDst = ZonedDateTime.of(
                2024, 3, 9, 12, 0, 0, 0, newYork);

        ZonedDateTime plusDay = beforeDst.plusDays(1);
        ZonedDateTime plus24Hours = beforeDst.plusHours(24);

        System.out.println("before=" + beforeDst);
        System.out.println("plusDay=" + plusDay);
        System.out.println("plus24Hours=" + plus24Hours);

        System.out.println("hoursForDay="
                + Duration.between(
                        beforeDst.toInstant(),
                        plusDay.toInstant()).toHours());

        System.out.println("hoursFor24Hours="
                + Duration.between(
                        beforeDst.toInstant(),
                        plus24Hours.toInstant()).toHours());
    }
}
~~~

~~~bash
javac -encoding UTF-8 ZonedDateTimeArithmeticDemo.java
java ZonedDateTimeArithmeticDemo
~~~

**Stdout:**

~~~text
before=2024-03-09T12:00-05:00[America/New_York]
plusDay=2024-03-10T12:00-04:00[America/New_York]
plus24Hours=2024-03-10T13:00-04:00[America/New_York]
hoursForDay=23
hoursFor24Hours=24
~~~

**Explanation:**

- **plusDays(1)** preserves the rule **"same local time on the next day"** in this case, so the actual elapsed time is **23 hours**.
- **plusHours(24)** advances exactly 24 hours on the timeline so the local clock becomes **13:00** because one hour was skipped.
- **plusDays(1)** does not guarantee every result keeps the exact local time: if the target time falls in a gap, ZonedDateTime applies its valid-time adjustment rule.

### 9.2. Period and Duration

**Period.ofDays(1)** is a **calendar span**, usually applied via date addition on ZonedDateTime. **Duration.ofDays(1)** is **86,400 seconds** as a Duration.

~~~java
ZonedDateTime a = beforeDst.plus(Period.ofDays(1));
ZonedDateTime b = beforeDst.plus(Duration.ofDays(1));
~~~

This is an **illustrative snippet**; `beforeDst` must be declared earlier and `Period` and `Duration` imported. In the DST example above, **a** behaves like `plusDays(1)`, while **b** behaves like `plusHours(24)`.

**Do not conflate "one calendar day" and "24 real hours"** when writing billing contracts, reminder schedules, SLAs, or expirations.

### 9.3. plusMonths and plusYears

**plusMonths(1)** or **plusYears(1)** on ZonedDateTime performs arithmetic on **local calendar fields**, then applies ZoneRules. If the target month does not have the old day-of-month, end-of-month clamping applies similarly to LocalDate.

If the requirement is **"scheduled monthly on the last day"**, explicitly design the end-of-month rule. Repeatedly adding 1 month from Jan 31 can lead to "Feb 29 then Mar 29" rather than automatically keeping the last day of each month.

### 9.4. Adding and subtracting into an overlap

When changing the local date-time of a ZonedDateTime into an overlap region, the API **prefers keeping the existing offset if that offset is still valid**; otherwise it uses the earlier offset per contract. Therefore, two sequences of operations on ZonedDateTime may land on opposite sides of an overlap if their prior offset state differs.

If you need the exact condition **"the second 01:30"**, express the offset or Instant explicitly rather than inferring it solely from LocalDateTime.

## 10. atStartOfDay and day boundaries by time zone

To find the **start of a local day** in a region:

~~~java
LocalDate day = LocalDate.of(2024, 3, 10);
ZoneId zone = ZoneId.of("America/New_York");

ZonedDateTime start = day.atStartOfDay(zone);
~~~

This is an **illustrative snippet**, requiring imports for **LocalDate**, **ZoneId**, and **ZonedDateTime**.

**LocalDate.atStartOfDay(zone)** determines the **earliest valid start-of-day instant** in the zone. It is not always exactly **00:00** in every region and on every historical date: if a region jumps its offset right at midnight, 00:00 may be skipped.

To determine the local day interval **[startDay, nextDay)** on the timeline:

~~~java
Instant startInstant =
        day.atStartOfDay(zone).toInstant();

Instant endInstant =
        day.plusDays(1)
                .atStartOfDay(zone)
                .toInstant();
~~~

**Do not replace with** **startInstant.plus(Duration.ofDays(1))** if the goal is "up to the start of the next day in that zone", because a day's length in a zone may not be 24 hours.

### 10.1. Day intervals should have an inclusive start and exclusive end

~~~text
[startInclusive, endExclusive)

An event belongs to local day D if:
  eventInstant >= startOfDay(D, zone)
  eventInstant <  startOfDay(D + 1, zone)
~~~

This condition avoids having to compute **"23:59:59.999999999"** and does not depend on the timestamp precision a database can store.

**Note on rare historical zones:** Some regions have skipped **an entire calendar day** when changing time zones. In such cases, two day boundaries can coincide and the day interval can be empty. A system with historical or global requirements should validate day-range validity against ZoneRules rather than assuming every date exists.

## 11. ZonedDateTime.now(Clock) and fixed-time testing

Ways to read the current date-time:

~~~java
ZonedDateTime systemDefault = ZonedDateTime.now();

ZonedDateTime inVietnam = ZonedDateTime.now(
        ZoneId.of("Asia/Ho_Chi_Minh"));

ZonedDateTime fromClock = ZonedDateTime.now(clock);
~~~

This is an **illustrative snippet**, requiring **Clock clock** to be declared and the corresponding types imported.

- **now()** relies on the system clock and the JVM's default ZoneId.
- **now(ZoneId)** uses the passed zone and the real clock.
- **now(Clock)** uses an injected Clock (containing an Instant and ZoneId), which is very useful for unit tests.
- Results change depending on execution time when using the real clock; **do not assert fixed stdout for now()**.

### 11.1. Complete example: Clock.fixed

Save as **ZonedDateTimeClockDemo.java**:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class ZonedDateTimeClockDemo {
    public static void main(String[] args) {
        Instant fixedInstant =
                Instant.parse("2026-01-01T23:30:00Z");

        Clock clock = Clock.fixed(
                fixedInstant,
                ZoneId.of("Asia/Ho_Chi_Minh"));

        ZonedDateTime now = ZonedDateTime.now(clock);

        System.out.println("now=" + now);
        System.out.println("instant=" + now.toInstant());
        System.out.println("again=" + ZonedDateTime.now(clock));
    }
}
~~~

~~~bash
javac -encoding UTF-8 ZonedDateTimeClockDemo.java
java ZonedDateTimeClockDemo
~~~

**Stdout:**

~~~text
now=2026-01-02T06:30+07:00[Asia/Ho_Chi_Minh]
instant=2026-01-01T23:30:00Z
again=2026-01-02T06:30+07:00[Asia/Ho_Chi_Minh]
~~~

**Explanation:** Clock fixes the Instant so repeated calls return the same time. The Clock's region zone determines the local date-time representation; the Instant remains **2026-01-01T23:30:00Z**.

**Recommendation:** Services working with time should receive Clock/ZoneId via dependency injection where appropriate. Avoid leaking the server's zone into user-facing calculations.

## 12. Parsing, formatting, and the two offset/ZoneId parts in data

An ISO-formatted ZonedDateTime string can have the structure:

~~~text
2026-01-02T09:30:00+07:00[Asia/Ho_Chi_Minh]
      local date/time  offset  [region zone]
~~~

**Offset** is needed to determine the Instant. **Region ZoneId** preserves time-zone rules. Therefore, a string containing only **2026-01-02T09:30** lacks sufficient information.

### 12.1. Parsing with the standard API

~~~java
ZonedDateTime parsed = ZonedDateTime.parse(
        "2026-01-02T09:30:00+07:00[Asia/Ho_Chi_Minh]");
~~~

This is an **illustrative snippet**, requiring **ZonedDateTime** imported. The default formatter is **DateTimeFormatter.ISO_ZONED_DATE_TIME**.

**ZonedDateTime.toString()** usually prints date-time, offset, and ZoneId if it is a region zone; however, the output format omits certain zero-valued fields per ISO standards. Do not hardcode character counts or expect seconds to always be printed.

### 12.2. Formatter with ZoneId and offset

Save as **ZonedDateTimeFormattingDemo.java**:

~~~java
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class ZonedDateTimeFormattingDemo {
    public static void main(String[] args) {
        ZonedDateTime time = ZonedDateTime.parse(
                "2026-01-02T09:30:00+07:00[Asia/Ho_Chi_Minh]");

        DateTimeFormatter formatter =
                DateTimeFormatter.ofPattern(
                        "dd/MM/uuuu HH:mm VV XXX",
                        Locale.ROOT);

        System.out.println("parsed=" + time);
        System.out.println("formatted=" + time.format(formatter));
        System.out.println("instant=" + time.toInstant());
    }
}
~~~

~~~bash
javac -encoding UTF-8 ZonedDateTimeFormattingDemo.java
java ZonedDateTimeFormattingDemo
~~~

**Stdout:**

~~~text
parsed=2026-01-02T09:30+07:00[Asia/Ho_Chi_Minh]
formatted=02/01/2026 09:30 Asia/Ho_Chi_Minh +07:00
instant=2026-01-02T02:30:00Z
~~~

**Pattern notes:**

- **uuuu** is proleptic year; **yyyy** is year-of-era.
- **MM** represents month, **mm** represents minute.
- **HH** is hour 0–23.
- **VV** is zone ID, e.g., Asia/Ho_Chi_Minh.
- **XXX** is the formatted offset such as +07:00 or Z.
- **z** is the textual zone name which can depend on Locale; do not use ambiguous abbreviations to uniquely identify a region.

### 12.3. Is the offset consistent or inconsistent with the ZoneId?

If data sends both an **offset** and a **region ZoneId**, they carry different pieces of information. In a DST zone, the valid offset for a local datetime can vary by season or policy. When historical accuracy matters, **validate consistency** rather than just parsing the string and trusting that the input offset always matches the date/zone.

**ZonedDateTime.ofStrict(local, offset, zone)** is the API to verify whether a specific offset is valid for a local date-time and zone. It is particularly useful for user-selected overlap data.

**Do not assume the parser will necessarily reject every string with a mismatched offset and ZoneId** the way `ofStrict` does. Read the parser/formatter contract; for business validation, check the local time – zone – offset tuple separately.

## 13. Equals, isEqual, isBefore, and compareTo

ZonedDateTime carries both **date-time representation** and determines an **Instant**. Thus there are two distinct questions:

1. **Do two values have the same local date-time, offset, and zone?** Use **equals(...)** when comparing ZonedDateTime objects by their components.
2. **Do two values represent the same point on the timeline?** Use **isEqual(...)** or **toInstant().equals(...)**.

**isBefore(...)** and **isAfter(...)** are based on timeline order.

~~~text
UTC:                 2026-01-01T23:30Z
Asia/Ho_Chi_Minh:    2026-01-02T06:30+07[Asia/Ho_Chi_Minh]

Two different local times.
Same Instant.
~~~

### 13.1. Complete example: same Instant does not mean equals

Save as **ZonedDateTimeEqualityDemo.java**:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

public class ZonedDateTimeEqualityDemo {
    public static void main(String[] args) {
        Instant instant =
                Instant.parse("2026-01-01T23:30:00Z");

        ZonedDateTime utc =
                instant.atZone(ZoneOffset.UTC);

        ZonedDateTime vietnam =
                instant.atZone(
                        ZoneId.of("Asia/Ho_Chi_Minh"));

        System.out.println("equals=" + utc.equals(vietnam));
        System.out.println("isEqual=" + utc.isEqual(vietnam));
        System.out.println("sameInstant="
                + utc.toInstant()
                        .equals(vietnam.toInstant()));

        System.out.println("compareToZero="
                + (utc.compareTo(vietnam) == 0));
    }
}
~~~

~~~bash
javac -encoding UTF-8 ZonedDateTimeEqualityDemo.java
java ZonedDateTimeEqualityDemo
~~~

**Stdout:**

~~~text
equals=false
isEqual=true
sameInstant=true
compareToZero=false
~~~

**Explanation:** **equals** inspects the date-time fields and zone; **isEqual** checks the same point on the timeline. ZonedDateTime's **compareTo** orders in enough detail to remain consistent with `equals`, not solely by Instant. Therefore, the same Instant represented in two different zones can yield **compareTo != 0**.

**When sorting event logs by occurrence time**, compare **toInstant()**:

~~~java
events.sort(Comparator.comparing(
        event -> event.occurredAt().toInstant()));
~~~

This is an **illustrative snippet**, assuming `events` is a `List` of objects with an `occurredAt()` method returning `ZonedDateTime`, and `Comparator` is imported. If you need a deterministic tie-breaker between events at the same Instant, add a secondary key (sequence/id) per business logic.

**Do not accidentally treat ZonedDateTime's compareTo as a "same Instant" check**; use **isEqual** for that.

## 14. ZonedDateTime is immutable and value-based

Like the main classes in `java.time`, **ZonedDateTime is immutable and thread-safe**. Methods like **plusDays**, **minusHours**, **withZoneSameInstant**, **withZoneSameLocal**, and **withEarlierOffsetAtOverlap** all return a new value without mutating the original instance.

~~~java
ZonedDateTime original = ZonedDateTime.of(
        2026, 1, 2, 9, 30, 0, 0,
        ZoneId.of("Asia/Ho_Chi_Minh"));

ZonedDateTime changed = original.plusDays(1);

// original is still 2026-01-02T09:30+07...
// changed has date 2026-01-03...
~~~

This is an illustrative snippet.

**Common mistake:**

~~~java
meeting.plusDays(1); // Return value discarded.
~~~

The value of `meeting` **does not change**. To update the variable:

~~~java
meeting = meeting.plusDays(1);
~~~

**Do not use == to compare two ZonedDateTime values** by value, and do not use ZonedDateTime as a monitor lock for `synchronized`. Use `equals`, `isEqual`, or compare Instants depending on the exact goal.

## 15. Tzdb and changing time-zone rules

Region ZoneIds are linked to **time-zone rules**. These rules are supplied through **ZoneRules** and the JDK environment's time-zone database, usually based on historical records and administrative decisions.

Practical points:

- A country/region can change its DST policy or offset in the future.
- After the JDK updates its tzdb, resolving **LocalDateTime + ZoneId** for a future event may yield a different expected offset.
- A **recorded Instant** remains the same point in time, even if its zoned display updates when historical/rule data changes.
- **Storing only the offset** loses the region rules needed for recurring schedules or a "09:00 local time" constraint.
- **Storing only LocalDateTime** loses the zone needed to resolve the Instant.

**Storage design should reflect the intent:**

| Business data | What to store? |
|---|---|
| Event that already occurred | **Instant** (and zone metadata if needed to explain display) |
| One-time appointment locked at a specific moment | **Instant** + zone/local time info for display/audit if needed |
| Meeting "09:00 every Monday in New York" | **LocalTime + recurrence dates/rules + ZoneId**, applying DST resolution rules when generating each occurrence |
| User entered a repeated time and chose a specific offset | Store **LocalDateTime + ZoneId + chosen offset** or resolved Instant; keep enough data to explain the decision |
| Delivery date without a time | **LocalDate**, using a zone only when deriving time boundaries |

**There is no single storage model right for all situations.** A financial system needs immutable timestamps; a recurring schedule usually needs local time and zone to reflect updated region rules in the future.

### 15.1. Format for storing zone information

An ISO string with a **[Europe/Paris]** suffix is handy for Java-to-Java communication, but **do not assume every external API understands bracketed region zones**. For broader integration, separate them explicitly:

~~~json
{
  "localDateTime": "2026-01-02T09:30:00",
  "zoneId": "Asia/Ho_Chi_Minh",
  "offset": "+07:00",
  "instant": "2026-01-02T02:30:00Z"
}
~~~

This is **illustrative JSON**. Store only the fields the application truly needs, and define how to handle conflicting redundant data. **Do not blindly trust an offset sent by a client**: validate with ZoneRules when necessary.

### 15.2. Databases and ORMs

When persisting ZonedDateTime via JDBC/ORM, **the semantics of TIMESTAMP, TIMESTAMP WITH TIME ZONE, and data precision depend on the database/driver**. Some systems only store **Instant/UTC** or offset, dropping the original **region ZoneId**. Therefore, round-trip tests against the production database and ORM configuration are essential.

**Do not assume a column named "TIMESTAMP WITH TIME ZONE" always preserves a region zone ID like Europe/Paris** across all DBMSs. If the business logic needs to keep the region ZoneId, store and map it explicitly.

## 16. Business example: recurring schedule by local time

Suppose a store in New York wants to schedule an inventory check at **09:00 local time** every day. What matters is **09:00 on the region's clock**, not simply adding a fixed 24 hours to the previous day's Instant.

One way to express this intent:

~~~java
ZoneId storeZone = ZoneId.of("America/New_York");
LocalTime localTime = LocalTime.of(9, 0);

LocalDate day = LocalDate.of(2024, 3, 9);

ZonedDateTime first = day.atTime(localTime)
        .atZone(storeZone);

ZonedDateTime next = day.plusDays(1)
        .atTime(localTime)
        .atZone(storeZone);
~~~

This is an illustrative snippet requiring the relevant `java.time` imports.

**Expected output under 2024 New York rules:**

~~~text
first = 2024-03-09T09:00-05:00[America/New_York]
next  = 2024-03-10T09:00-04:00[America/New_York]
~~~

Both run at 09:00 on the local clock, but because of the DST transition, the elapsed time between the two Instants is **23 hours**.

**If you want the task to run strictly every 24 real hours**, that is a different requirement and should use Instant/Duration. Do not blur the boundary between "recurring by civil calendar" and "recurring by elapsed duration."

### 16.1. When the scheduled time falls in a gap or overlap

**An example like 09:00** typically avoids DST transition hours in the New York example, but a recurring schedule at **02:30** can hit a gap, and a schedule at **01:30** can hit an overlap.

Decide on the policy upfront:

- **GAP:** skip the run, shift to a valid time, or reject the configuration?
- **OVERLAP:** run once (earlier/later offset), run twice, or require selection?
- **Time-zone policy changes:** use the new rules when generating future occurrences or preserve already-committed Instants?
- **Retry:** if a job fails, retries must avoid duplicating non-idempotent actions.

**ZonedDateTime only resolves time**, it does not provide a scheduler, retry policy, or transaction management for the system.

## 17. Common pitfalls

### Mistake 1 — treating ZoneId as only the current offset

~~~java
// Unsuitable for schedules following New York across seasons:
ZoneOffset fixed = ZoneOffset.ofHours(-5);
~~~

If the business uses New York, pick **ZoneId.of("America/New_York")** to get zone rules.

### Mistake 2 — assuming a LocalDateTime always maps to one Instant

During an overlap there are **two offsets**; during a gap there are **zero offsets**. Check **getValidOffsets** or define an explicit policy.

### Mistake 3 — forgetting that atZone can adjust times in a gap

~~~java
LocalDateTime local =
        LocalDateTime.of(2024, 3, 10, 2, 30);

ZonedDateTime zdt =
        local.atZone(ZoneId.of("America/New_York"));
~~~

The result is **03:30**, no longer 02:30. If the application needs to validate user-entered time, you cannot simply call `atZone` and assume everything stays unchanged.

### Mistake 4 — overlap without distinguishing the first and second occurrence

~~~java
LocalDateTime repeated =
        LocalDateTime.of(2024, 11, 3, 1, 30);
~~~

This is not enough to know whether the user chose 01:30 at offset **-04** or **-05**. Use **getValidOffsets**, **withEarlierOffsetAtOverlap/withLaterOffsetAtOverlap**, and **ofStrict** per policy.

### Mistake 5 — using withZoneSameLocal to display an Instant in another zone

**withZoneSameLocal** can alter the Instant. When changing the display zone of an event that already happened, use **withZoneSameInstant**.

### Mistake 6 — assuming plusDays(1) always equals adding 24 hours

ZonedDateTime handles **calendar days**, while **plusHours(24)** handles **elapsed duration**. DST can make a day 23 or 25 hours long.

### Mistake 7 — adding months as 30 days

**plusMonths(1)** uses calendar month rules; **Duration.ofDays(30)** is a fixed length. They are not equivalent.

### Mistake 8 — formatting local time without ZoneId/offset and storing it as a timestamp

~~~java
String localOnly = zdt.toLocalDateTime().toString();
~~~

This value has lost its zone and offset. In an overlap, the exact Instant may not be recoverable. If a timestamp is needed, store **Instant** or full contract data.

### Mistake 9 — using equals to ask "is this the same point in time?"

Two ZonedDateTimes in different zones can represent the same Instant yet have **equals==false**. Use **isEqual** or compare `toInstant()`.

### Mistake 10 — thinking compareTo only inspects Instant

**ZonedDateTime.compareTo** also examines components to remain consistent with `equals`. When sorting chronologically, use **Comparator.comparing(ZonedDateTime::toInstant)** or compare Instants directly.

### Mistake 11 — reading ZoneId.systemDefault in multi-region business logic

The server may be in UTC while customers are in New York/Vietnam; the local date from the same Instant can differ. Pass the zone belonging to the user/location.

### Mistake 12 — trusting client-supplied offsets without verification

A string may combine an incompatible local time, offset, and zone. If strict validation is required, use **ZoneRules.getValidOffsets** and **ofStrict**.

### Mistake 13 — calling getTransition(...).isGap() without checking for null

For normal local datetimes, **getTransition(...)** can return **null**. Check for null first or start with **getValidOffsets(...)**.

### Mistake 14 — thinking ZonedDateTime handles all recurring schedules automatically

This class does not decide whether to run once or twice in an overlap, nor does it provide a scheduler or transactions. The application must define the policy.

### Mistake 15 — using objects as locks or comparing with ==

ZonedDateTime is immutable/value-based; do not rely on object identity. Use **equals/isEqual** as appropriate, and use a dedicated synchronization mechanism.

### Mistake 16 — hardcoding timezone abbreviations like EST/PST

Abbreviations can be ambiguous or fail to reflect DST history. Prefer region ZoneIds like **America/New_York**. When processing external input, specify valid IDs and mapping rules clearly.

### Mistake 17 — believing tzdb never changes

Time-zone rules are governed by administrative regulations and updated in JDK releases. For future schedules, understand the boundary between a **committed Instant** and a **local time that must remain stable**.

### Mistake 18 — assuming a parsed ZonedDateTime retains the original zone ID

Many parsers/schemas only support offsets or normalize timestamps. Choose a format with complete information and round-trip test the exact components (Instant, ZoneId, offset) your application needs to preserve.

## 18. Testing checklist

When building a time-zone-aware system, include tests for:

1. **Normal times:** exactly one offset for a LocalDateTime in a ZoneId.
2. **Gap:** zero valid offsets, default shift rule, and application rejection policy.
3. **Overlap:** two valid offsets, two distinct Instants, and earlier/later choices.
4. **ofStrict:** valid offset succeeds; invalid offset fails.
5. **withZoneSameInstant:** Instant must remain unchanged after switching zones.
6. **withZoneSameLocal:** local date-time is preserved when valid; Instant may change.
7. **plusDays vs plusHours:** test across DST transition days.
8. **plusMonths/plusYears:** month-end dates and clamping rules where needed.
9. **Clock.fixed:** current date-time in tests is deterministic.
10. **Parse/format:** preserves required zone, offset, and Instant across round-trips.
11. **ZoneRules transitions:** `getTransition` is only dereferenced when non-null.
12. **Equality:** same Instant in different zones has `isEqual` true, `equals` false.
13. **Day boundaries:** `startOfDay` of the next day is not assumed to be exactly 24 hours later.
14. **Region time zones:** IDs belong to the valid list, avoiding ambiguous abbreviations.
15. **Database:** precision and timezone/region ID are actually persisted per contract.
16. **Historical/future:** tests cover historical DST data and rules supported by the environment.
17. **Shared data:** types are immutable; no reliance on object identity.
18. **Recurring schedules:** explicit gap/overlap and retry policies, no silent defaults.

### 18.1. Tests should use deterministic values

The examples in this lesson pin **2024** or **2026**, yielding predictable stdout under the corresponding time-zone rules. Do not write unit tests comparing a fixed value against **ZonedDateTime.now()** reading the real clock. Use **Clock.fixed** to control the outcome.

**Note:** zone rules can update when the JDK/tzdb changes, especially for future schedules. Tests should document assumptions about regions/dates rather than treating an offset result as an eternal truth across all tzdb versions and eras.

## 19. Self-check exercises

**Question 1.** How does ZonedDateTime differ from LocalDateTime? Can ZonedDateTime be converted to an Instant?

**Question 2.** Is the ZoneId **America/New_York** always at offset **-05:00**?

**Question 3.** When `ZoneRules.getValidOffsets(local).size()` returns **0**, what is this situation called?

**Question 4.** When `size()` returns **2**, has a user who only entered LocalDateTime + ZoneId uniquely identified an Instant?

**Question 5.** In the New York gap **2024-03-10T02:30**, what time does **local.atZone(newYork)** default to?

**Question 6.** In the New York overlap **2024-11-03T01:30**, what are the two valid offsets and how far apart are they on the timeline?

**Question 7.** How does **ZonedDateTime.ofStrict(...)** differ from **LocalDateTime.atZone(...)** when encountering a gap?

**Question 8.** What is the difference between **withZoneSameInstant(paris)** and **withZoneSameLocal(paris)**?

**Question 9.** Starting at **2024-03-09T12:00 in New York**, how do the results of **plusDays(1)** and **plusHours(24)** differ?

**Question 10.** Why shouldn't **LocalDate.atStartOfDay(zone)** be replaced by attaching UTC 00:00?

**Question 11.** For the same Instant displayed in UTC and Vietnam, can **equals** be false while **isEqual** is true?

**Question 12.** Why shouldn't a daily 09:00 appointment in a DST region be generated by adding 86,400 seconds to the previous Instant?

**Question 13.** To detect whether a local datetime falls in a gap or overlap before saving, which API should be used?

**Question 14.** When the same local datetime occurs in an overlap and the user chooses the second occurrence, which API specifies the offset?

**Question 15.** If an application wants the "createdAt of an event", should it prefer Instant or a zoneless LocalDateTime?

**Question 16.** If an API only returns offset `+01:00`, can the original region ZoneId such as `Europe/Paris` be reliably recovered?

**Question 17.** If Java/tzdb is updated under new time-zone regulations, can the resolution of future schedules from LocalDateTime + ZoneId change?

**Question 18.** When parsing a date-time string containing both an offset and a region ZoneId, how do you check that the supplied offset is actually valid for that local date-time and zone?

### Answers

1. **ZonedDateTime has a ZoneId and valid offset**, sufficient to determine an Instant; LocalDateTime only has local date and time.
2. **No.** New York can change its offset due to DST and historical region rules.
3. **Gap**, a non-existent local time.
4. **Not yet.** An overlap has **two offsets**, so a policy or specific offset must be chosen.
5. **2024-03-10T03:30-04:00[America/New_York]** under default resolution.
6. **-04:00** and **-05:00**, two Instants **1 hour** apart.
7. **ofStrict** rejects invalid offsets with `DateTimeException`; **atZone** shifts the time past the gap by default.
8. **SameInstant** keeps the point in time and changes the displayed time; **SameLocal** tries to preserve the local time and may change the Instant.
9. **plusDays(1)** becomes **2024-03-10T12:00-04:00**, **23h** later; **plusHours(24)** becomes **13:00-04:00**, exactly **24h** later.
10. Because the start of day in a zone has a regional offset and could even fall in a gap; UTC midnight is usually not the start of day in that location.
11. **Yes.** `equals` compares ZonedDateTime components, while `isEqual` checks the same Instant.
12. Because a calendar day can be 23 or 25 hours long; you need to compute the next day in the zone at the local time.
13. **zone.getRules().getValidOffsets(local)**, combined with **getTransition(local)** if there is an offset transition.
14. **withLaterOffsetAtOverlap()** or **ofStrict(local, chosenOffset, zone)**.
15. **Instant** to store a point on the timeline; ZonedDateTime can be used when region semantics are also needed.
16. **No.** An offset is not a region identifier; multiple regions can share the same offset.
17. **Yes.** Region policies/tzdb can change; you need rules for how to update schedules and committed instants.
18. Use **ZoneRules.getValidOffsets(local)** to check the supplied offset, or **ZonedDateTime.ofStrict(local, offset, zone)** to reject invalid pairs.

## 20. Summary and official documentation

**ZonedDateTime models "local date-time + ZoneId + valid offset"**, letting you preserve the user's calendar representation while determining an Instant. The core value of ZoneId is the **set of time-zone rules**, not just the current UTC offset.

Principles to remember:

- **Instant → ZonedDateTime** by ZoneId is unambiguous because an Instant determines one valid offset for the zone.
- **LocalDateTime → ZonedDateTime** can hit **normal (1 offset)**, **gap (0 offsets)**, or **overlap (2 offsets)**.
- **atZone/of** has automatic gap/overlap resolution rules; **ofStrict/getValidOffsets** supports strict control when needed.
- **withZoneSameInstant** preserves the Instant, while **withZoneSameLocal** tries to preserve local time and can change the Instant.
- **plusDays/plusMonths** operate on the local calendar, **plusHours/Duration** operate on the timeline; these two concepts differ around DST.
- **equals** differs from **isEqual** when comparing two ZonedDateTimes in different zones representing the same Instant.
- **ZonedDateTime is immutable**, and can be paired with **Clock.fixed** for deterministic tests.
- **Region time zones have historical rules and can change in the future**; appointment and log data design must distinguish preserving wall time from preserving Instant.

**Official Oracle Java API documentation still applicable:**

- [ZonedDateTime — Java SE 26: normal/gap/overlap, ofStrict, zone switching, and calendar arithmetic](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html)
- [ZoneRules — Java SE 26: getValidOffsets, getTransition, offset rules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html)
- [ZoneId — Java SE 26: region zones and timezone identity](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html)
- [ZoneOffset — Java SE 26: UTC offset](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneOffset.html)
- [ZoneOffsetTransition — Java SE 26: gap/overlap transitions](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneOffsetTransition.html)
- [Instant — Java SE 26: points on the timeline](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html)
- [LocalDateTime — Java SE 26: local date-time and atZone](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDateTime.html)
- [Clock — Java SE 26: now(Clock), fixed clock, and testing](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html)
- [DateTimeFormatter — Java SE 26: ISO_ZONED_DATE_TIME and format patterns](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html)

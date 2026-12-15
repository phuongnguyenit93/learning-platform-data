# Modeling Birthdays, Opening Hours, and Work Schedules with java.time (Java 8+)

## 1. Choosing the Right Data Types Before Writing Code

A customer and store management application deals with three very different concepts:

- A person was born on **29/02/2000**. This data is a **calendar date**, not a UTC point in time.
- A store normally opens at **09:00** and closes at **17:00**. That is a **local wall-clock time**, applied repeatedly.
- The store operates Monday through Friday, yet Friday also has a **22:00–02:00** shift plus certain holidays. This is a **weekly calendar rule**, not a single timestamp.

Therefore you should not use one data type for every case. The **java.time** API, introduced in Java 8, remains the current date-time system for modeling these semantics.

| Kind of information | Recommended type | Contains a zone? |
| --- | --- | --- |
| Birth date, holiday, specific off day | **LocalDate** | No |
| Opening/closing time of day | **LocalTime** | No |
| Weekday for weekly schedules | **DayOfWeek** | No |
| Month–day anniversary | **MonthDay** | No |
| Wall-clock date and time, zone not yet assigned | **LocalDateTime** | No |
| Time-zone rules of a facility | **ZoneId** | Has region rules |
| Specific date/time resolved to a region | **ZonedDateTime** | Yes |
| Absolute real-world instant | **Instant** | Stores no region name |
| Calendar years/months/days | **Period** | No |
| Elapsed duration in seconds/nanos | **Duration** | No |

Weekly schedules usually combine **DayOfWeek + LocalTime windows + ZoneId + LocalDate exceptions**. To answer "is the store open right now?", you must first convert the **Instant under evaluation** into the facility's local time.

This article includes three runnable programs, all tested: a full schedule-modeling program on JDK 17, a Java 8-compatible example, and a program demonstrating DST boundaries. Features such as record declarations (Java 16+) and collection factories **List.of/Set.of** (Java 9+) are clearly noted; the core `java.time` types have existed since Java 8.

## 2. Birth Dates: LocalDate, Not Instant

**LocalDate** represents year–month–day in the ISO-8601 calendar without time, offset, or time zone.

~~~java
LocalDate birthDate = LocalDate.of(2000, 2, 29);
LocalDate parsed = LocalDate.parse("2000-02-29");

System.out.println(birthDate);              // 2000-02-29
System.out.println(birthDate.equals(parsed)); // true
~~~

This is an illustrative example inside a method that imports **java.time.LocalDate**. LocalDate is immutable: you can pass it between components without worrying about other code mutating the date in the instance.

**Do not use Instant for a birth date** when business rules only know the calendar date on paper. For instance, attaching `"2000-02-29T00:00:00Z"` and displaying it in a region with a negative offset can turn the date into Feb 28. That injects a UTC birth-hour assumption not present in the source data.

**Do not use LocalDateTime just to hold a birth date**: it adds artificial hour/minute fields. Store **DATE** per your database/driver contract when the data is date-only.

### Validating Dates

~~~java
LocalDate.of(2000, 2, 29); // Valid.

// LocalDate.of(2025, 2, 29); // DateTimeException: invalid date.
~~~

The **of** and **parse** methods validate the calendar. Do not accept ambiguous month–day strings like `"03/04/2025"` from an API without an agreed format.

**Historical note:** LocalDate uses ISO proleptic Gregorian rules. For modern civil calendar data this is normally the right choice; historical calendar research requires dedicated rules.

## 3. Age, Anniversaries, and Feb 29 Birthdays

If you need completed years as of a reference date:

~~~java
LocalDate birthday = LocalDate.of(2000, 2, 29);
LocalDate today = LocalDate.of(2025, 5, 1);

int age = Period.between(birthday, today).getYears();
// 25
~~~

**Period.between** uses calendar years, months, and days rather than dividing total seconds by 365 days. When obtaining the actual current date, evaluate "today" in the **business-relevant time zone**, such as the customer's or facility's region.

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate localToday = LocalDate.now(businessZone);
~~~

**In tests, prefer Clock.fixed** so tests do not depend on the run date; the main example in Section 9 demonstrates this.

If you only need month–day for a birthday greeting feature:

~~~java
MonthDay anniversary = MonthDay.from(birthday);
System.out.println(anniversary); // --02-29
~~~

**MonthDay** does not retain the birth year. For someone born on Feb 29, common years require an **explicit business policy**: pick Feb 28, Mar 01, or another rule. Never assume library behavior represents a universal legal rule.

~~~java
MonthDay leapDay = MonthDay.of(2, 29);

System.out.println(leapDay.atYear(2025));
// 2025-02-28
~~~

**MonthDay.atYear(2025)** clamps Feb 29 to Feb 28 because 2025 is not a leap year. If the product chooses Mar 01, implement that special case explicitly and test it. **LocalDate.plusYears** also has an adjustment rule when a date does not exist in the target year; do not use it blindly as a birthday policy.

**Birth date** and **annual anniversary date** mean different things: one always keeps the birth year, while the other may need adjustment to fit the current calendar year.

## 4. LocalTime for Recurring Opening Hours

**LocalTime** stores hour–minute–second–nano within a day, with no date or time zone.

~~~java
LocalTime opens = LocalTime.of(9, 0);
LocalTime closes = LocalTime.parse("17:00");

System.out.println(opens);  // 09:00
System.out.println(closes); // 17:00
~~~

A rule like "opens at 09:00 daily" must stay anchored to the wall clock where the store operates. Do not permanently convert it to `"02:00Z"` assuming it stays valid every year: a `ZoneId`'s offset rules can change over time.

### Input Bounds: [start, end)

For same-day hours 09:00–17:00, specify boundaries explicitly:

- **09:00** counts as open (start inclusive).
- **16:59** counts as open.
- **17:00** no longer counts as open (end exclusive).
- **08:59** is not open yet.

~~~java
static boolean withinDay(
        LocalTime time, LocalTime start, LocalTime end) {
    return !time.isBefore(start) && time.isBefore(end);
}
~~~

The condition above is valid only when **start < end on the same day**. Do not use it directly for 22:00–02:00, because across midnight `end` is smaller than `start` under `LocalTime` comparison.

### LocalTime Has No Hour 24:00

Valid hours are **00–23**. `LocalTime.of(24, 0)` is invalid. To end at midnight, model it as **00:00 of the following day**. For **24/7** opening or closed all day, use explicit **ALL_DAY/CLOSED** states rather than inferring them from `start == end`.

## 5. Weekly Work Schedules: DayOfWeek and EnumMap

A store might have this schedule template:

| Day | Opening windows |
| --- | --- |
| MONDAY | 09:00–17:00 |
| TUESDAY | 09:00–17:00 |
| WEDNESDAY | 09:00–17:00 |
| THURSDAY | 09:00–17:00 |
| FRIDAY | 09:00–17:00 and 22:00–02:00 |
| SATURDAY | No dedicated shifts |
| SUNDAY | Closed |

**DayOfWeek** is the enum used as key, and **LocalDate.getDayOfWeek()** returns the corresponding weekday.

~~~java
DayOfWeek day = LocalDate.of(2025, 4, 28).getDayOfWeek();
System.out.println(day); // MONDAY
~~~

**EnumMap<DayOfWeek, List<Window>>** is a well-suited structure: each key is a day of the week, and the value holds multiple time windows.

~~~java
Map<DayOfWeek, List<Window>> weekly =
        new EnumMap<>(DayOfWeek.class);
~~~

Here **Window** is an application-defined class/record. A single day can have **two shifts** to exclude a lunch break: 09:00–12:00 and 13:00–17:00. Do not use a single 09:00–17:00 span and try to tack on lunch-break exceptions at every evaluation site.

In ISO order, `DayOfWeek.MONDAY.getValue()` is 1 and `SUNDAY` is 7. Display conventions for the first day of the week vary by locale, yet this enum's values remain fixed. A weekly schedule is a **recurring template**, not a single `LocalDateTime` object.

## 6. Overnight Shifts: You Must Check the Previous Day Too

A shift from **22:00 Friday to 02:00 Saturday** has two parts:

~~~text
Friday 22:00 --------- Saturday 00:00 --------- 02:00
    [opening-date part]       [next-day part]
                                                closes
~~~

If you only check `weekly.get(SATURDAY)`, you see Saturday has no shifts and wrongly return false at **01:00 Saturday**, even though the shift that started Friday is still active.

Given two `LocalTime`s `start` and `end`:

- If **start < end**, the entire window lies on the start date and checks **start <= time < end**.
- If **start > end**, the window crosses midnight. The start date is open from `start` onward; the next day is open from 00:00 until before `end`.
- If **start == end**, do not guess whether that means 24 hours or empty; require an explicit status.

The model can use a record (Java 17+):

~~~java
record Window(LocalTime start, LocalTime end) {
    Window {
        Objects.requireNonNull(start);
        Objects.requireNonNull(end);
        if (start.equals(end)) {
            throw new IllegalArgumentException(
                    "Define closed/all-day hours separately");
        }
    }

    boolean onOpeningDate(LocalTime time) {
        return !time.isBefore(start)
                && (start.isBefore(end) ? time.isBefore(end) : true);
    }

    boolean afterMidnight(LocalTime time) {
        return start.isAfter(end) && time.isBefore(end);
    }
}
~~~

**onOpeningDate** handles the portion of the shift belonging to its start date; **afterMidnight** checks the early-morning tail of a shift that started the previous day. **LocalTime.of(0,0)** marks the start of the new day, not an hour `24:00` stored on the same day.

**Closing time 02:00 is not considered open**, because `afterMidnight` uses **isBefore(end)**. That prevents overlap between adjacent shifts.

## 7. ZoneId: Local Wall-Clock Schedules Need a Location

A `LocalTime` rule of 09:00 does not say which time zone it belongs to. If a user in another country asks whether the store is open, never evaluate using the browser's time or the server's default time.

~~~java
ZoneId storeZone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant now = Instant.parse("2025-04-28T02:00:00Z");

ZonedDateTime local = now.atZone(storeZone);
System.out.println(local.toLocalDate()); // 2025-04-28
System.out.println(local.toLocalTime()); // 09:00
~~~

**Instant** identifies a real moment in time; **ZoneId** contains the rules for converting it to local date and time. In some regions, offsets change seasonally or by national legislation.

**Do not equate ZoneOffset with ZoneId.** Offset `+07:00` merely states a fixed difference from UTC, whereas `ZoneId` `"Asia/Ho_Chi_Minh"` represents a region with historical/rule data. When building long-lived recurring schedules, store the facility's `ZoneId` rather than locking in today's offset for all future years.

Steps to answer "is it open?":

1. Receive the evaluation moment as an `Instant`.
2. Convert the `Instant` to a `ZonedDateTime` in the store's `ZoneId`.
3. Extract local `LocalDate`, `LocalTime`, and `DayOfWeek`.
4. Apply date-specific exception rules, same-day windows, and the previous day's overnight shift.
5. Return a boolean or a richer status object per contract.

## 8. Holidays, Special Shifts, and Precedence Order

A weekly template does not handle public holidays, maintenance, events, or unscheduled closures. Use **LocalDate** to specify exception dates on the local calendar.

~~~java
Set<LocalDate> closedDates =
        Set.of(LocalDate.of(2025, 4, 30));
~~~

**Set.of** was introduced in Java 9. For Java 8, use `HashSet` or another suitable structure. This is an example of a date the store explicitly closes, not a statement about holiday laws for all locations.

### Example Policy

- If the **current local date** is in `closedDates`, the store is closed all day.
- If not closed, check opening windows starting on the current date.
- If not open yet, check the post-midnight portion of an overnight shift starting yesterday, provided **yesterday was not closed all day**.
- If neither shift source matches, return false.

**Under this policy, a holiday closes even the carryover tail of yesterday's night shift**, even if yesterday was a working day. That is a choice made in this demo, not a mandatory rule for every store. If you want yesterday's shift to continue into the holiday, adjust the precedence order.

### Single-Day Special Hours

If day X opens 10:00–14:00 instead of 09:00–17:00, you can add a **Map<LocalDate,List<Window>> specialHours** and an override rule. However, handle overnight shifts from the previous day explicitly, because overriding day X's hours does not automatically decide whether to cancel a carryover past midnight.

**Establish clear ownership:** weekly hours, full-day closures, override hours, overnight-shift carryover policy, and emergency overrides should have a documented and tested precedence order. Avoid hard-coding holidays in Java source files if facility locations change frequently.

## 9. Complete Java 17 Program: Birthdays, Weekly Schedule, and Overnight Shifts

The program uses store timezone **Asia/Ho_Chi_Minh**. All test moments are fixed `Instant`s so stdout does not depend on run date.

Create file **BirthdayOpeningHoursDemo.java**:

~~~java
import java.time.*;
import java.util.*;

public class BirthdayOpeningHoursDemo {
    record Window(LocalTime start, LocalTime end) {
        Window {
            Objects.requireNonNull(start);
            Objects.requireNonNull(end);
            if (start.equals(end)) {
                throw new IllegalArgumentException(
                        "Define closed/all-day hours separately");
            }
        }

        boolean onOpeningDate(LocalTime time) {
            return !time.isBefore(start)
                    && (start.isBefore(end) ? time.isBefore(end) : true);
        }

        boolean afterMidnight(LocalTime time) {
            return start.isAfter(end) && time.isBefore(end);
        }
    }

    static boolean isOpen(Instant instant, ZoneId storeZone,
            Map<DayOfWeek, List<Window>> weekly,
            Set<LocalDate> closedDates) {
        ZonedDateTime local = instant.atZone(storeZone);
        LocalDate date = local.toLocalDate();
        if (closedDates.contains(date)) {
            return false;
        }
        LocalTime time = local.toLocalTime();
        for (Window w : weekly.getOrDefault(
                date.getDayOfWeek(), List.of())) {
            if (w.onOpeningDate(time)) {
                return true;
            }
        }
        LocalDate yesterday = date.minusDays(1);
        if (!closedDates.contains(yesterday)) {
            for (Window w : weekly.getOrDefault(
                    yesterday.getDayOfWeek(), List.of())) {
                if (w.afterMidnight(time)) {
                    return true;
                }
            }
        }
        return false;
    }

    static void show(String label, String timestamp, ZoneId zone,
            Map<DayOfWeek, List<Window>> weekly,
            Set<LocalDate> closedDates) {
        Instant instant = Instant.parse(timestamp);
        ZonedDateTime local = instant.atZone(zone);
        System.out.println(label + ": " + local.toLocalDate() + " "
                + local.toLocalTime() + " -> "
                + isOpen(instant, zone, weekly, closedDates));
    }

    public static void main(String[] args) {
        ZoneId storeZone = ZoneId.of("Asia/Ho_Chi_Minh");
        LocalDate birthDate = LocalDate.of(2000, 2, 29);
        Clock testClock = Clock.fixed(
                Instant.parse("2025-05-01T00:00:00Z"), storeZone);
        LocalDate today = LocalDate.now(testClock);

        System.out.println("birth date: " + birthDate);
        System.out.println("today: " + today);
        System.out.println("age: "
                + Period.between(birthDate, today).getYears());
        System.out.println("birthday month-day: "
                + MonthDay.from(birthDate));

        Map<DayOfWeek, List<Window>> weekly =
                new EnumMap<>(DayOfWeek.class);
        Window daytime = new Window(
                LocalTime.of(9, 0), LocalTime.of(17, 0));
        for (DayOfWeek day : List.of(DayOfWeek.MONDAY,
                DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY,
                DayOfWeek.THURSDAY, DayOfWeek.FRIDAY)) {
            weekly.put(day, List.of(daytime));
        }
        weekly.put(DayOfWeek.FRIDAY, List.of(
                daytime, new Window(
                        LocalTime.of(22, 0), LocalTime.of(2, 0))));
        Set<LocalDate> closedDates =
                Set.of(LocalDate.of(2025, 4, 30));

        show("monday opens", "2025-04-28T02:00:00Z",
                storeZone, weekly, closedDates);
        show("monday closes", "2025-04-28T10:00:00Z",
                storeZone, weekly, closedDates);
        show("holiday", "2025-04-30T03:00:00Z",
                storeZone, weekly, closedDates);
        show("friday late", "2025-05-02T15:00:00Z",
                storeZone, weekly, closedDates);
        show("saturday spill", "2025-05-02T18:00:00Z",
                storeZone, weekly, closedDates);
        show("saturday closes", "2025-05-02T19:00:00Z",
                storeZone, weekly, closedDates);
        show("saturday daytime", "2025-05-03T03:00:00Z",
                storeZone, weekly, closedDates);
    }
}
~~~

Compile/run on JDK 17+:

~~~bash
javac BirthdayOpeningHoursDemo.java
java BirthdayOpeningHoursDemo
~~~

**Verified Stdout:**

~~~text
birth date: 2000-02-29
today: 2025-05-01
age: 25
birthday month-day: --02-29
monday opens: 2025-04-28 09:00 -> true
monday closes: 2025-04-28 17:00 -> false
holiday: 2025-04-30 10:00 -> false
friday late: 2025-05-02 22:00 -> true
saturday spill: 2025-05-03 01:00 -> true
saturday closes: 2025-05-03 02:00 -> false
saturday daytime: 2025-05-03 10:00 -> false
~~~

### Meaning of the Output

- **birth date** is a `LocalDate` with no time/offset; **Period.between** yields 25 completed years on the test date.
- **monday opens**: 02:00 UTC equals 09:00 local, right at the start of the window, so open.
- **monday closes**: 10:00 UTC equals 17:00 local, right at the end of the window, so closed.
- **holiday**: although Wednesday normally opens 09:00–17:00, Apr 30 is in `closedDates`, making it closed.
- **friday late**: 22:00 Friday is the start of the night shift, so open.
- **saturday spill**: 01:00 Saturday matches the carryover end of Friday's shift, so open.
- **saturday closes**: 02:00 is no longer inside the window, returning false.
- **saturday daytime**: no Saturday daytime shift and no active night shift carryover, so closed.

The program never fabricates an "Instant of birth". Nor does it read the system time zone, compare wall-clock strings as UTC timestamps, or flatten every shift into fixed timestamps across all weeks.

## 10. Standalone Java 8-Only Example

For a store that only opens within the same day, the check is simpler and compiles on plain Java 8. This example uses no records or newer collection factories.

Create **BasicLocalHoursJava8.java**:

~~~java
import java.time.*;

public class BasicLocalHoursJava8 {
    public static void main(String[] args) {
        LocalDate birthDate = LocalDate.parse("2000-02-29");
        LocalTime opens = LocalTime.parse("09:00");
        LocalTime closes = LocalTime.parse("17:00");
        LocalTime visitor = LocalTime.parse("16:59");

        boolean inside =
                !visitor.isBefore(opens) && visitor.isBefore(closes);
        boolean atClosing =
                !closes.isBefore(opens) && closes.isBefore(closes);

        System.out.println("birth date: " + birthDate);
        System.out.println("open at 16:59: " + inside);
        System.out.println("open at 17:00: " + atClosing);
    }
}
~~~

Compile with JDK 8 or a JDK targeting Java 8:

~~~bash
javac BasicLocalHoursJava8.java
java BasicLocalHoursJava8
~~~

Stdout:

~~~text
birth date: 2000-02-29
open at 16:59: true
open at 17:00: false
~~~

This is the **same-day start < end model**. Do not reuse this condition verbatim for overnight schedules or schedules needing exceptions, `DayOfWeek`, and `ZoneId`. The complete example in Section 9 addresses those requirements.

## 11. Weekly Recurring Rules vs. Dated Events

**Recurring rule**: "every Monday at 09:00" uses **DayOfWeek + LocalTime + ZoneId**. It applies across many weeks and years.

**Specific event**: "appointment at 09:00 on 2025-05-05 in Paris" requires a **LocalDateTime** plus **ZoneId** to resolve a zoned date-time, which can then convert to an `Instant`.

~~~java
LocalDate day = LocalDate.of(2025, 5, 5);
LocalTime time = LocalTime.of(9, 0);
ZoneId zone = ZoneId.of("Europe/Paris");

LocalDateTime wallTime = day.atTime(time);
ZonedDateTime appointment = wallTime.atZone(zone);
Instant instant = appointment.toInstant();
~~~

This illustrative snippet requires `import java.time.*;`. Once `ZoneId` is chosen and transition rules are resolved, `Instant` represents the absolute timestamp of the event.

**Do not take one Monday's Instant and add 7 * 24 hours for every week in a DST region.** A recurring 09:00 opening on a local wall clock changes its UTC offset between winter and summer.

If a database schedule represents an **already assigned specific shift**, you can store the start `LocalDate`, local window, and `ZoneId`/DST policy, then resolve the `Instant` of each shift boundary when running timekeeping or creating appointments.

## 12. DST: Local Time Can Fail to Exist or Occur Twice

Some `ZoneId`s have **daylight saving time (DST)**. During clock changes, there can be:

- **Gap**: a `LocalDateTime` in the region is skipped; e.g., 02:30 does not exist during the spring transition night.
- **Overlap**: a `LocalDateTime` occurs twice, each time with a different offset; the two 02:30 occurrences are not the same `Instant`.

Consequently **LocalDateTime does not determine a unique Instant** in these cases. When converting to `ZonedDateTime`, the library uses default rules; scheduling business logic may need a different policy.

Create file **LocalScheduleDstDemo.java** (Java 17+):

~~~java
import java.time.*;
import java.time.zone.*;

public class LocalScheduleDstDemo {
    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");

        LocalDateTime spring =
                LocalDateTime.of(2025, 3, 30, 2, 30);
        System.out.println("gap offsets: "
                + paris.getRules().getValidOffsets(spring).size());
        System.out.println("gap resolved: " + spring.atZone(paris));

        LocalDateTime autumn =
                LocalDateTime.of(2025, 10, 26, 2, 30);
        System.out.println("overlap offsets: "
                + paris.getRules().getValidOffsets(autumn).size());

        ZonedDateTime earlier = autumn.atZone(paris);
        ZonedDateTime later =
                earlier.withLaterOffsetAtOverlap();

        System.out.println("earlier: " + earlier);
        System.out.println("later: " + later);
        System.out.println("same local fields: "
                + earlier.toLocalDateTime().equals(
                        later.toLocalDateTime()));
        System.out.println("same instant: "
                + earlier.toInstant().equals(later.toInstant()));

        MonthDay leapBirthday = MonthDay.of(2, 29);
        System.out.println("feb29 at non-leap year: "
                + leapBirthday.atYear(2025));
    }
}
~~~

Run:

~~~bash
javac LocalScheduleDstDemo.java
java LocalScheduleDstDemo
~~~

**Stdout verified with 2025 timezone rules:**

~~~text
gap offsets: 0
gap resolved: 2025-03-30T03:30+02:00[Europe/Paris]
overlap offsets: 2
earlier: 2025-10-26T02:30+02:00[Europe/Paris]
later: 2025-10-26T02:30+01:00[Europe/Paris]
same local fields: true
same instant: false
feb29 at non-leap year: 2025-02-28
~~~

**ZoneRules.getValidOffsets(LocalDateTime)** returns zero offsets when local time falls in a gap, two offsets in an overlap, and one offset in normal cases. **atZone** automatically shifts across gaps and picks an offset in overlaps; **withLaterOffsetAtOverlap** selects the later offset.

**Impact on opening hours**: a local rule 02:00–03:00 can cross a nonexistent or repeated hour. An algorithm evaluating per **Instant** can pass through both occurrences of a repeated hour. Decide whether the store is open during both occurrences, only one, or follows a special shift transition rule. For timekeeping, record the actual **Instant** or offset for each clock-in/clock-out.

**tzdb note:** timezone data can change due to legal decisions in individual countries. Examples use past dates for illustration; future schedules must be tested against deployed timezone data.

## 13. Period and Duration: "One Day" Can Differ from 24 Hours

**Period** describes calendar years/months/days. **Duration** describes elapsed time in seconds/nanos.

~~~java
ZonedDateTime start = ZonedDateTime.of(
        2025, 3, 29, 12, 0, 0, 0,
        ZoneId.of("Europe/Paris"));

ZonedDateTime calendarDay =
        start.plus(Period.ofDays(1));
ZonedDateTime after24Hours =
        start.plus(Duration.ofDays(1));
~~~

When Paris switches to summer time on 2025-03-30, **calendarDay** has local time **12:00** the next day, whereas **after24Hours** is **13:00** the next day. The two values are not the same `Instant`.

Therefore:

- "Still opens tomorrow at 09:00" is a calendar rule using **LocalDate + LocalTime + ZoneId**.
- "After exactly 24 hours" is an elapsed-time requirement, so use **Duration/Instant**.
- "Every Monday at 09:00" is a weekly rule, not adding a fixed number of seconds.

An actual employee shift spanning DST must clarify whether pay is based on **elapsed hours**, **published schedule hours**, or a specific labor rule. Never compute hours worked by subtracting two date-less `LocalTime`s.

## 14. Clock: Testing Time Without Depending on Today's Real Date

Zero-argument **LocalDate.now()** or **LocalTime.now()** depends on the system and may use the default zone. That makes tests flaky near midnight or when CI runs in a different country.

`java.time`'s **Clock** lets you inject the time source into services:

~~~java
ZoneId storeZone = ZoneId.of("Asia/Ho_Chi_Minh");

Clock clock = Clock.fixed(
        Instant.parse("2025-05-01T00:00:00Z"),
        storeZone);

LocalDate today = LocalDate.now(clock);
// 2025-05-01
~~~

Production can use a system clock created by the application; tests use a fixed clock. At processing boundaries, passing **Instant at** directly into an `isOpen` method makes testing 09:00/17:00/02:00 boundary points even simpler.

### A Common Mistake

A schedule-checking function calls `LocalDate.now()` to get the weekday, and separately calls `Instant.now()` to get the time. If run right at midnight, the two calls can land on different moments. **Capture a single Instant** and convert it to a `ZonedDateTime` in the business zone before reading date, time, and `DayOfWeek`.

## 15. Modeling Employee Shifts

A weekly schedule shows planned shifts; tracking actual work hours requires additional data:

| Business need | Additional representation needed |
| --- | --- |
| A specific shift this Friday | Start `LocalDate` + `Window`/`ZoneId` |
| Actual clock-in/clock-out times | `Instant` of each event, optionally storing zone/offset for audit |
| 22:00–02:00 shift | Start date and next-day carryover end |
| Mid-shift break | Two or more `Window`s or dedicated break records |
| Biweekly rotating shift | Cycle anchor date, not only `DayOfWeek` |
| Special holiday | `LocalDate` + override policy |
| Open all day / closed all day | Explicit status instead of `start==end` |
| Reassigning a shift after publishing | Versioning, change history, and notification policy |
| Totaling hours across DST | `Instant`/`Duration` plus timekeeping policy |

**For opening hours**, overlapping `Window`s can still be checked with "matches at least one window" to produce a boolean. **For total worked hours**, overlaps can double-count hours; validate or merge intervals according to business rules.

If a shift exceeds 24 hours, a `Window` of two `LocalTime`s lacks enough information: model it with dated endpoints or a multi-day shift model.

## 16. Database Storage and API Exchange

Data must preserve its exact meaning:

- **Birth date:** `LocalDate` ↔ appropriate `DATE` type.
- **Opening time:** `LocalTime` ↔ timezone-free `TIME` type, when driver/DB support it properly.
- **Weekly schedule:** `DayOfWeek` + a list of `Window`s.
- **Business zone:** `ZoneId` as a standard region ID, such as `"Asia/Ho_Chi_Minh"`.
- **Closures and exceptions:** `LocalDate`, along with precedence level and data source.
- **Check-in/out:** `Instant` or a timestamp with clear instant semantics.

**Do not claim all SQL TIMESTAMP types share the same semantics across all DBs.** JDBC drivers, `TIMESTAMP WITH TIME ZONE`, and session timezones vary across vendors. Test actual mappings rather than guessing from column names.

Example JSON with clear semantics:

~~~json
{
  "birthDate": "2000-02-29",
  "businessZone": "Asia/Ho_Chi_Minh",
  "weeklyHours": {
    "MONDAY": [{"start": "09:00", "end": "17:00"}],
    "FRIDAY": [
      {"start": "09:00", "end": "17:00"},
      {"start": "22:00", "end": "02:00"}
    ]
  },
  "closedDates": ["2025-04-30"]
}
~~~

**In this contract**, `start` after `end` represents an overnight shift. `22:00–02:00` is not a nonsensical interval; cross-day semantics are defined by the application. If an API allows `start==end`, specify whether it means an error, `CLOSED`, or `ALL_DAY`; never let two systems interpret it differently.

Interchange formats like **yyyy-MM-dd** and **HH:mm** are clearer than locale-dependent language strings. For user display, use **DateTimeFormatter** with the right locale/format; never use display strings as the sole data storage format.

## 17. Common Mistakes to Avoid

1. **Turning a birth date into UTC midnight:** can shift the displayed date across zones. When only the date is known, use `LocalDate`.
2. **Turning weekly opening hours into an Instant:** a single `Instant` cannot model a recurring rule; use `LocalTime`/`DayOfWeek`/`ZoneId`.
3. **Relying on the server's default timezone:** evaluate schedules explicitly in `businessZone`.
4. **Checking only today's DayOfWeek:** misses the carryover tail of yesterday's night shift.
5. **Leaving `start==end` undefined:** causes one reader to assume 24 hours and another to assume closed.
6. **Using an inclusive end bound for closing time:** can cause two adjacent shifts to count the boundary point twice.
7. **Comparing overnight LocalTimes as same-day:** 22:00 > 02:00 in `LocalTime` value; date context is needed.
8. **Adding 7*24 hours to an Instant for weekly schedules in DST zones:** can drift off local wall-clock time.
9. **Assuming Feb 29 occurs every year:** define a birthday policy for non-leap years.
10. **Ignoring gaps/overlaps:** a `LocalDateTime` may not exist or may correspond to two `Instant`s.
11. **Using current ZoneOffset instead of ZoneId long-term:** a fixed offset lacks year-round region rules.
12. **Using sleep or the real clock in schedule unit tests:** use `Clock.fixed` or fixed `Instant`s instead.
13. **Double-counting overlapping Windows:** boolean "is open" differs from total duration.
14. **Assuming every calendar day is 24 real hours:** `Period` and `Duration` diverge across DST.

## 18. Pre-Production Deployment Checklist

**Model:** are birth date, local opening time, and weekly schedule stored separately? Is `ZoneId` stored? Are weekly templates separated from concrete shifts? Are holidays and special opening hours modeled?

**Boundaries:** start-inclusive and end-exclusive? Are 24h/closed rules explicit? How are multiple windows on one day evaluated? How do overnight shifts check the previous day's schedule?

**Correctness:** are Feb 29, leap years, holidays, DST transitions, near-midnight shifts, and 09:00, 16:59, 17:00, 02:00 tested? Are `Instant`s from multiple user time zones tested to confirm identical status at the store?

**Data:** are input validation, null handling, date/month formats, DB timestamps, and session timezones verified? Is `tzdb` kept updated for future schedules? Are full-day closures distinguished from special-hours overrides?

**Testing:** use `Clock.fixed`, `Instant.parse` with `Z`, and explicit `ZoneId`; avoid depending on current time or default locale.

## 19. Exercises and Answers

### Exercise 1 — Choose the Right Type

**Prompt:** birth date 1990-08-15, opening time 08:30 Monday to Friday, transaction timestamp 2025-05-01T03:00:00Z.

**Solution:** `LocalDate` for birth date, `LocalTime` for opening time, `DayOfWeek` for weekly pattern, `ZoneId` for location, `Instant` for transaction timestamp.

### Exercise 2 — Is Closing Time Considered Open?

~~~java
LocalTime start = LocalTime.of(9, 0);
LocalTime end = LocalTime.of(17, 0);
LocalTime atStart = start;
LocalTime atEnd = end;
boolean first = !atStart.isBefore(start) && atStart.isBefore(end);
boolean last = !atEnd.isBefore(start) && atEnd.isBefore(end);
~~~

**Answer:** `first = true`; `last = false`. That is the **`[start,end)`** interval contract.

### Exercise 3 — Saturday 01:00 When Only Friday Has a Night Shift?

**Answer:** still open if Friday's schedule includes a 22:00–02:00 shift and no exception policy closes all of Saturday. You must check the **previous day's** shifts.

### Exercise 4 — Does Start Equal to End Mean 24 Hours?

**Answer:** not by default. The sample code throws `IllegalArgumentException`; products should use explicit `CLOSED`/`ALL_DAY` states.

### Exercise 5 — Does Someone Born on Feb 29 Have a Birthday on Feb 29, 2025?

**Answer:** no such date exists. `MonthDay.of(2,29).atYear(2025)` returns Feb 28 per API contract; a product can choose Mar 01 under an explicit policy.

### Exercise 6 — Checking a Store in Paris at an Instant from a Customer in Tokyo?

**Answer:** convert the `Instant` to a `ZonedDateTime` in **Europe/Paris**, not Tokyo's date/time. Evaluate Paris's `LocalDate`/`LocalTime`/`DayOfWeek` schedule at that `Instant`.

### Exercise 7 — Counting Hours Worked by an Employee Across DST?

**Answer:** if **real elapsed duration** is needed, use clock-in/clock-out `Instant`s and `Duration.between`. If contractual work hours are needed, define an explicit business rule for skipped or repeated DST hours.

### Exercise 8 — Why Avoid Calling LocalDate.now() Directly in All Tests?

**Answer:** results depend on the host machine's date and time zone. Use `Clock.fixed` or pass a reference `LocalDate`/`Instant` for repeatable tests.

## 20. Summary and Current References

1. **LocalDate** for birth dates/holidays, without attaching a fake UTC instant.
2. **LocalTime** for opening/closing hours, carrying no date or time zone.
3. **DayOfWeek + List<Window> + ZoneId** for recurring weekly work schedules.
4. **LocalDate holidays** and **special hours** must have clear precedence relative to weekly schedules.
5. **Overnight shifts** must inspect the previous day's carryover portion; `02:00` is exclusive if the shift runs until `02:00`.
6. **Instant** expresses a real point in time; evaluate schedules by converting it to the store's `ZonedDateTime`.
7. **ZoneId differs from ZoneOffset**: region names carry rules; fixed offsets do not suffice for schedules spanning seasons.
8. **DST** creates gaps and overlaps, so a `LocalDateTime` does not always map to a single unique `Instant`.
9. **Period** is calendar days; **Duration** is elapsed seconds; they differ across DST.
10. **MonthDay** serves annual anniversaries; Feb 29 needs a non-leap-year policy.
11. **Clock.fixed** provides deterministic testing. The core `java.time` APIs in this article have existed since Java 8 and remain in use in modern JDKs.

### Official Java SE 25 Documentation

- Package `java.time`, guide to choosing types for birth dates and opening hours: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/package-summary.html
- `LocalDate`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html
- `LocalTime`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalTime.html
- `DayOfWeek`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/DayOfWeek.html
- `MonthDay` and Feb 29: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/MonthDay.html
- `ZoneId` and `ZoneRules`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZoneId.html and https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/zone/ZoneRules.html
- `ZonedDateTime` with DST: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html
- `Instant`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Instant.html
- `Clock`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Clock.html
- `Period` and `Duration`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Period.html and https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Duration.html

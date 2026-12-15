# with, plus, minus, and New Objects in Java Local Date/Time

In Java 8's `java.time`, local date/time classes such as `LocalDate`, `LocalTime`, and `LocalDateTime` are **immutable objects**. The methods `with(...)`, `plus(...)`, and `minus(...)` **do not modify the existing object**; instead they return **an adjusted or computed date/time value**. To use the new value, you must assign the result to a variable, return it from a method, pass it to the next step, or chain further method calls on the result.

~~~java
LocalDate original = LocalDate.of(2024, 2, 28);
LocalDate next = original.plusDays(1);

System.out.println(original); // 2024-02-28
System.out.println(next);     // 2024-02-29
~~~

This illustrative code snippet requires `import java.time.LocalDate;` inside a Java class. `original` remains Feb 28; `next` represents Feb 29 of leap year 2024.

**Three groups of operations have distinct meanings:**

- `with(...)`: adjusts **a field or applies a calendar rule** (e.g., set month to 2, set hour to 9, find last day of month).
- `plus(...)`: **adds an amount of time or calendar units** (e.g., add 7 days, 1 month, 90 minutes).
- `minus(...)`: **subtracts an amount of time or calendar units** (e.g., go back 2 weeks, 3 hours).

These APIs **remain supported and applicable in modern Java**. This lesson focuses directly on **Local Date and Time**: `LocalDate`, `LocalTime`, `LocalDateTime`, `Period`, `Duration`, `ChronoUnit`, `ChronoField`, and `TemporalAdjusters`. The complete example uses only APIs available since Java 8 and runs on JDK 17+.

## 1. Mental Model: Immutable Values, Reassignable Reference Variables

With a mutable type like `StringBuilder`, a method can modify content inside the same object. With `LocalDate`, `LocalTime`, and `LocalDateTime`, transformation methods never alter the original object's state:

~~~java
LocalDate start = LocalDate.of(2024, 1, 31);
start.plusDays(1); // The result is discarded.

System.out.println(start); // STILL 2024-01-31
~~~

To advance the `start` variable to the next day:

~~~java
start = start.plusDays(1);
System.out.println(start); // 2024-02-01
~~~

In the assignment above, **the reference held by `start` switches to the result**, rather than the old object being modified. If another part of the program still holds a reference to the old date value, it continues to see the old date.

**Do not interpret "returns a new object" as "always returns a distinct instance by reference identity".** When a transformation causes no change in value, the API may return the existing instance itself, such as `date.plusDays(0)` or `date.withYear(date.getYear())`. The important contract is **the resulting value** and **that the original object is never mutated**; do not rely on `a == b` or memory identity.

### Comparing Values Correctly

~~~java
LocalDate a = LocalDate.of(2024, 2, 29);
LocalDate b = LocalDate.parse("2024-02-29");

System.out.println(a.equals(b)); // true
~~~

Standard date/time classes are **value-based classes**. Use `equals` to compare values; use `isBefore` / `isAfter` when temporal ordering is needed. Never use reference identity (`==`) as a business rule, and never synchronize via `synchronized(date)` on a value-based object.

## 2. Three Local Classes: Equally Immutable, Different Temporal Scopes

| Class | What does it hold? | Representative methods | What is absent |
| --- | --- | --- | --- |
| `LocalDate` | ISO year, month, day | `withYear`, `withMonth`, `plusDays`, `minusMonths` | Hour, minute, second, zone, offset |
| `LocalTime` | Hour, minute, second, nano within a day | `withHour`, `withMinute`, `plusMinutes`, `minusHours` | Date and time zone |
| `LocalDateTime` | `LocalDate` + `LocalTime` | `withDayOfMonth`, `withHour`, `plusDays`, `plusHours` | Zone, UTC offset |
| `Period` | Calendar years/months/days | `Period.ofMonths(1)` | Not a fixed number of seconds |
| `Duration` | Time length in seconds/nanoseconds | `Duration.ofMinutes(90)` | Not calendar month/day rules |

**Local** here means **not bound to a time zone**. `LocalDateTime.of(2024, 3, 1, 9, 0)` expresses 09:00 on March 1, without saying whether it is 09:00 in Hanoi, Paris, or UTC. Immutability alone does not solve time-zone interpretation; when an absolute instant is needed, add `ZoneId`/`ZoneOffset` per business rules or choose `Instant`/`ZonedDateTime`.

### Differences When Crossing Midnight

~~~java
LocalTime clockTime = LocalTime.of(23, 45);
System.out.println(clockTime.plusMinutes(30)); // 00:15

LocalDateTime atNight =
    LocalDateTime.of(2024, 2, 28, 23, 45);
System.out.println(atNight.plusMinutes(30)); // 2024-02-29T00:15
~~~

`LocalTime` wraps around within 24 hours and **carries no information that a new day has started**. `LocalDateTime` includes a date, so crossing midnight advances to the next day. Both leave the source instance unchanged.

## 3. `with(...)`: Setting a Field or Adjusting by Rule

`with` expresses the operation "give me the date/time **with field X equal to value Y**", not "add Y units".

### 3.1. Type-Specific Convenience Methods

~~~java
LocalDate date = LocalDate.of(2024, 5, 20);

LocalDate january = date.withMonth(1);
LocalDate first = date.withDayOfMonth(1);
LocalDate newYear = date.withYear(2025);

// date     = 2024-05-20
// january  = 2024-01-20
// first    = 2024-05-01
// newYear  = 2025-05-20
~~~

`withMonth(1)` sets **month 1 = January**, not "add one month". `withDayOfMonth(1)` sets day of month to 1; it is not equivalent to `plusDays(1)`.

For times:

~~~java
LocalTime time = LocalTime.of(16, 45, 30);

LocalTime opening = time.withHour(9);
LocalTime rounded = time.withMinute(0);

// opening = 09:45:30
// rounded = 16:00:30
~~~

Note that `withMinute(0)` **does not automatically zero out seconds/nanos**. If you want the exact "top of the hour" at `09:00:00`, chain `withHour(9).withMinute(0).withSecond(0).withNano(0)` or use `truncatedTo(ChronoUnit.HOURS)` depending on intent.

With `LocalDateTime`, a single object holds both date and time parts:

~~~java
LocalDateTime meeting =
    LocalDateTime.of(2024, 5, 20, 16, 45);

LocalDateTime moved =
    meeting.withDayOfMonth(1).withHour(9);

// meeting = 2024-05-20T16:45
// moved   = 2024-05-01T09:45
~~~

### 3.2. Generic Form `with(TemporalField, long)`

`java.time` types implement the `Temporal` interface across their supported field ranges:

~~~java
LocalDate base = LocalDate.of(2024, 2, 15);

LocalDate first = base.with(ChronoField.DAY_OF_MONTH, 1);
// 2024-02-01

LocalDateTime dateTime =
    LocalDateTime.of(2024, 2, 15, 14, 20);

LocalDateTime morning =
    dateTime.with(ChronoField.HOUR_OF_DAY, 9);
// 2024-02-15T09:20
~~~

This snippet requires importing `java.time.temporal.ChronoField` when placed in a program. `ChronoField.DAY_OF_MONTH` is a **calendar field**, not an addition/subtraction unit. Writing `LocalDate.with(ChronoField.HOUR_OF_DAY, 9)` is invalid because `LocalDate` has no hour field, normally throwing `UnsupportedTemporalTypeException`.

**Prefer** `withDayOfMonth(1)` or `withHour(9)` when an expressive method exists. Use `with(ChronoField, value)` when the field is chosen dynamically or when writing generic `Temporal` logic.

### 3.3. `with(TemporalAdjuster)`: Calendar Adjustment Strategies

`TemporalAdjusters` provides many useful rules:

~~~java
LocalDate date = LocalDate.of(2024, 2, 15);

LocalDate lastDay =
    date.with(TemporalAdjusters.lastDayOfMonth());
// 2024-02-29

LocalDate nextMonday =
    date.with(TemporalAdjusters.next(DayOfWeek.MONDAY));
// 2024-02-19
~~~

`lastDayOfMonth()` finds the end of the month, accounting for leap years. `next(MONDAY)` always finds a Monday **after** the current date; `nextOrSame(MONDAY)` allows keeping the current date if it is already Monday. Similarly, there are `firstDayOfMonth`, `lastDayOfYear`, `previous`, `previousOrSame`, and `firstInMonth`.

When building work schedules, `with(TemporalAdjusters.nextOrSame(DayOfWeek.MONDAY))` expresses "on the upcoming Monday or today" much more clearly than manually computing offsets with `DayOfWeek.getValue()` and adjusting fields.

**Limitation of custom adjusters:** `TemporalAdjuster` is an interface allowing custom implementations. Do not assume every custom lambda/implementation is pure or thread-safe; when used across threads, implementers must honor the contract, avoid mutating inputs, and return a compatible result type.

## 4. `plus(...)`: Adding an Amount, Potentially Crossing Day/Month/Year Boundaries

### 4.1. `LocalDate`

Familiar methods:

~~~java
LocalDate date = LocalDate.of(2024, 2, 28);

LocalDate nextDay = date.plusDays(1);     // 2024-02-29
LocalDate nextWeek = date.plusWeeks(1);   // 2024-03-06
LocalDate nextMonth = date.plusMonths(1); // 2024-03-28
LocalDate nextYear = date.plusYears(1);   // 2025-02-28
~~~

`plusDays` steps across real ISO calendar days, automatically handling month lengths and leap years. `plusWeeks(1)` is equivalent to adding seven days for `LocalDate`. `plusMonths` and `plusYears` add by **calendar months/years**, so they apply special rules when the day of month is invalid in the result.

### 4.2. `LocalTime`

~~~java
LocalTime time = LocalTime.of(23, 40);

LocalTime later = time.plusMinutes(30); // 00:10
LocalTime earlier = time.minusHours(2); // 21:40
~~~

`LocalTime` performs arithmetic on hours, minutes, seconds, and nanos, wrapping after `23:59:59...`. It gives no indication of "yesterday/tomorrow" because it lacks a date. If you need a point in time combining date and time, use `LocalDateTime` or an appropriate zoned type.

### 4.3. `LocalDateTime`

~~~java
LocalDateTime late =
    LocalDateTime.of(2024, 2, 28, 23, 30);

LocalDateTime twoHoursLater = late.plusHours(2);
// 2024-02-29T01:30

LocalDateTime dayLater = late.plusDays(1);
// 2024-02-29T23:30

LocalDateTime monthLater = late.plusMonths(1);
// 2024-03-28T23:30
~~~

`LocalDateTime.plusHours(2)` advances the date component when crossing midnight. Still, it remains **local calendar/clock arithmetic without a time zone**: the object itself does not handle DST or zone rules.

### 4.4. Generic Form `plus(long, TemporalUnit)`

~~~java
LocalDate start = LocalDate.of(2024, 2, 15);

LocalDate afterTwoWeeks =
    start.plus(2, ChronoUnit.WEEKS);
// 2024-02-29
~~~

`ChronoUnit` specifies the **unit of amount**, such as `DAYS`, `WEEKS`, `MONTHS`, `YEARS`, `HOURS`, `MINUTES`. Choose a unit compatible with the type:

- `LocalDate` supports day/larger units such as `DAYS`/`MONTHS`/`YEARS`, not `HOURS`.
- `LocalTime` supports hour/minute/second/nano units, not calendar days or months.
- `LocalDateTime` supports both calendar day units and hour/minute/second units as applicable.

Use `date.plusDays(2)` when the logic clearly says "two days"; use the generic form when the unit comes from controlled configuration. Do not pass an arbitrary unit without checking `isSupported(...)` if configuration input may be invalid.

## 5. `minus(...)`: Subtracting an Amount, Not Mutating In Place

`minus` is conceptually symmetric to `plus`:

~~~java
LocalDate date = LocalDate.of(2024, 3, 2);

LocalDate yesterday = date.minusDays(1);
// 2024-03-01

LocalDate threeDaysAgo = date.minusDays(3);
// 2024-02-28

LocalDate previousMonth = date.minusMonths(1);
// 2024-02-02
~~~

Other overloads include `minusWeeks`, `minusYears`, `minus(long, ChronoUnit)`, and `minus(TemporalAmount)`; `LocalTime` offers `minusHours`, `minusMinutes`, and `minusSeconds`. Just like `plus`, **the source value remains unchanged**.

Example:

~~~java
LocalDateTime due =
    LocalDateTime.of(2024, 3, 1, 8, 0);

LocalDateTime reminder = due.minusHours(12);
// 2024-02-29T20:00
~~~

### Negative Numbers and Equivalent Expressions

Within valid value bounds, `date.plusDays(-3)` means the same result as `date.minusDays(3)`; `date.minusMonths(-1)` equals `date.plusMonths(1)`. However, because the methods perform range checking and handle extreme `long` values, **do not manually rewrite** `minusDays(x)` as `plusDays(-x)` by negating `x` when `x == Long.MIN_VALUE` — `-Long.MIN_VALUE` overflows `long`. Use the provided API so it applies exact range checks and throws when out of bounds.

## 6. Comparing `with` Against `plus`/`minus` on the Same Data

| Business requirement | Example | Meaning |
| --- | --- | --- |
| Set month to February in the same year | `date.withMonth(2)` | Set **MONTH_OF_YEAR = 2** |
| Add two calendar months | `date.plusMonths(2)` | Advance by months, potentially across years |
| Set day of month to the 1st | `date.withDayOfMonth(1)` | Pick start of the existing month |
| Move to the next day | `date.plusDays(1)` | Advance one day |
| Go back one week | `date.minusWeeks(1)` | Go back seven calendar days |
| Set hour to 9 o'clock | `time.withHour(9)` | Replace hour field, keeping minutes/seconds |
| Advance 9 hours | `time.plusHours(9)` | Add hours to current time, possibly crossing midnight |
| Get last day of the month | `date.with(lastDayOfMonth())` | Apply calendar rule |
| Subtract 90 minutes from date-time | `dateTime.minusMinutes(90)` | Shift 90 minutes within LocalDateTime |

**Easy-to-confuse example:**

~~~java
LocalDate date = LocalDate.of(2024, 12, 15);

System.out.println(date.withMonth(1));
// 2024-01-15 (still year 2024)

System.out.println(date.plusMonths(1));
// 2025-01-15 (advanced to year 2025)
~~~

`withMonth(1)` does not mean "next month", and `plusMonths(1)` does not mean "set month to 1". To make code self-documenting, prefer explicit method names rather than using `with(ChronoField.MONTH_OF_YEAR,...)` for everything.

## 7. Month Boundaries, Leap Years, and the *Clamp* Rule

Months have 28, 29, 30, or 31 days. When adding months/years or **replacing month/year**, the resulting day of month might be invalid.

### 7.1. `plusMonths` and `withMonth` Can Pick the Last Valid Day of the Month

~~~java
LocalDate jan31 = LocalDate.of(2024, 1, 31);

LocalDate plusFebruary = jan31.plusMonths(1);
// 2024-02-29

LocalDate setFebruary = jan31.withMonth(2);
// 2024-02-29
~~~

These operations do not produce `2024-02-31`; they preserve the day of month if valid, or adjust to the **last valid day** of the target month. 2024 is a leap year so it becomes Feb 29; in non-leap 2025 it becomes Feb 28.

`plusYears` and `withYear` can also adjust leap days:

~~~java
LocalDate leapDay = LocalDate.of(2024, 2, 29);

System.out.println(leapDay.plusYears(1));
// 2025-02-28

System.out.println(leapDay.withYear(2025));
// 2025-02-28
~~~

This is a **special rule for operations that can produce an invalid date when changing month/year**, not a blanket promise that every `with` method silently fixes invalid requests.

### 7.2. `withDayOfMonth` Throws When Asked for a Nonexistent Day

~~~java
LocalDate feb = LocalDate.of(2024, 2, 29);

// feb.withDayOfMonth(31); // DateTimeException
~~~

`withDayOfMonth(31)` explicitly requests **the 31st day of February**. It throws `DateTimeException` rather than silently becoming Feb 29. Likewise `LocalDate.of(2023, 2, 29)` is invalid and throws `DateTimeException` upon creation.

**Rules to remember:**

- `plusMonths`, `minusMonths`, `plusYears`, `minusYears`, `withMonth`, and `withYear` can adjust to the last day of the month when needed.
- `withDayOfMonth` and `withDayOfYear` require the day field to be valid for the resulting date/month/year; otherwise they throw.
- Do not generalize a specific method's behavior to every `with/plus/minus` overload or custom `TemporalField` implementation.

### 7.3. Adding One Month Twice Can Differ from Adding Two Months Once

A case that directly affects billing schedules:

~~~java
LocalDate anchor = LocalDate.of(2024, 1, 31);

LocalDate step1 = anchor.plusMonths(1); // 2024-02-29
LocalDate step2 = step1.plusMonths(1);  // 2024-03-29

LocalDate direct = anchor.plusMonths(2); // 2024-03-31
~~~

**`anchor.plusMonths(1).plusMonths(1) != anchor.plusMonths(2)` by value** in this example. The reason is that after the first step, the original 31st was **clamped** to 29, so the second step starts from day 29. When each period is computed from the **original anchor**, March still has a 31st day.

### 7.4. Designing an End-of-Month Schedule Without "Day Drift"

If the business rule is "the last day of each month starting from a reference month", use an explicit anchor and rule:

~~~java
LocalDate anchor = LocalDate.of(2024, 1, 31);

for (int monthOffset = 1; monthOffset <= 3; monthOffset++) {
    LocalDate periodEnd = anchor.plusMonths(monthOffset)
        .with(TemporalAdjusters.lastDayOfMonth());
    System.out.println(periodEnd);
}

// 2024-02-29
// 2024-03-31
// 2024-04-30
~~~

A different rule — such as "day 30, or the last day of the month if the month has no day 30" — must be modeled and tested explicitly. Do not assume every billing contract means "end of month".

## 8. `Period` and `Duration`: Calendar Amounts vs. Time Amounts

### 8.1. `Period` for Years, Months, Days

~~~java
LocalDate start = LocalDate.of(2024, 1, 31);

LocalDate next = start.plus(Period.ofMonths(1));
// 2024-02-29

LocalDate previous = start.minus(Period.ofDays(7));
// 2024-01-24
~~~

`Period` is an immutable value holding **years, months, and days**. It suits calendar-based deadlines: extending by 1 month, stepping back 2 weeks by days, or computing dates after a number of months. One month does not default to 30 days; one year does not default to 365 days.

### 8.2. `Duration` for Seconds and Nanoseconds

~~~java
LocalDateTime start =
    LocalDateTime.of(2024, 2, 28, 23, 30);

LocalDateTime later =
    start.plus(Duration.ofMinutes(90));
// 2024-02-29T01:00
~~~

`Duration` is useful for time amounts in hours/minutes/seconds/nanos. `LocalDateTime` supports adding a `Duration` because it has hour and minute fields. `LocalDate` **does not support** hour/second units; calling `LocalDate.plus(Duration.ofHours(24))` violates the contract and throws `UnsupportedTemporalTypeException`. Do not assume "24 hours automatically converts to one day" for every temporal type.

**Timezone distinction:** `LocalDateTime` knows nothing about DST. `plusHours(24)` at the `LocalDateTime` level is arithmetic on local date-time fields. If you need 24 hours **on the real timeline**, move the problem to `Instant` or `ZonedDateTime` with the proper `ZoneId`. Across a DST boundary, adding **one calendar day** and adding **24 real hours** can yield different results.

### 8.3. Choosing Units by Intent

| Need | Usually appropriate approach |
| --- | --- |
| Extend by one calendar month | `LocalDate.plusMonths(1)` or `plus(Period.ofMonths(1))` |
| Remind three days before due date | `LocalDate.minusDays(3)` |
| Add 45 minutes to local time | `LocalTime.plusMinutes(45)` |
| Shift local appointment by 90 minutes | `LocalDateTime.plus(Duration.ofMinutes(90))` |
| Measure 90 actual elapsed minutes of a session | `Instant`/`Duration` |
| Pick last day of current month | `with(TemporalAdjusters.lastDayOfMonth())` |

## 9. Chaining: Building Date/Time Pipelines Without Mutating the Original Variable

One benefit of immutable operations is being able to **compose multiple steps cleanly**:

~~~java
LocalDate today = LocalDate.of(2024, 2, 28);

LocalDate result = today
    .plusMonths(1)
    .withDayOfMonth(1)
    .minusDays(1);

// today  = 2024-02-28
// result = 2024-02-29
~~~

Step-by-step explanation:

1. `plusMonths(1)` → `2024-03-28`.
2. `withDayOfMonth(1)` → `2024-03-01`.
3. `minusDays(1)` → `2024-02-29`.

For "end of current month", `today.with(TemporalAdjusters.lastDayOfMonth())` is usually **shorter and expresses the intent better**. Chaining is helpful only when the reader easily understands the rule; do not chain obscure calls just for clever syntax.

**Do not drop intermediate results:**

~~~java
LocalDate day = LocalDate.of(2024, 2, 28);

day.plusMonths(1);
day.withDayOfMonth(1);
day.minusDays(1);

// day is still 2024-02-28; previous results were discarded.
~~~

If not chaining, reassign at each step:

~~~java
day = day.plusMonths(1);
day = day.withDayOfMonth(1);
day = day.minusDays(1);
~~~

This reassigns the `day` variable without mutating the old date object.

## 10. Complete Java Program with Deterministic Output

Save the following program as **`LocalDateTimeTransformDemo.java`**. All APIs used have existed since Java 8, so the program compiles on JDK 17+ and can be verified with `javac --release 8` on modern JDKs.

~~~java
import java.time.DateTimeException;
import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.Period;
import java.time.DayOfWeek;
import java.time.temporal.ChronoField;
import java.time.temporal.ChronoUnit;
import java.time.temporal.TemporalAdjusters;
import java.time.temporal.UnsupportedTemporalTypeException;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class LocalDateTimeTransformDemo {

    public static void main(String[] args) {
        LocalDate janEnd = LocalDate.of(2024, 1, 31);

        System.out.println("jan=" + janEnd);
        System.out.println("plusMonth=" + janEnd.plusMonths(1));
        System.out.println("withMonth=" + janEnd.withMonth(2));
        System.out.println("twiceOneMonth="
                + janEnd.plusMonths(1).plusMonths(1));
        System.out.println("directTwoMonths="
                + janEnd.plusMonths(2));
        System.out.println("janStill=" + janEnd);

        LocalDate leapDay = LocalDate.of(2024, 2, 29);
        System.out.println("plusYear=" + leapDay.plusYears(1));
        System.out.println("withYear=" + leapDay.withYear(2025));

        LocalDate feb = LocalDate.of(2024, 2, 15);
        System.out.println("lastFebruary="
                + feb.with(TemporalAdjusters.lastDayOfMonth()));
        System.out.println("nextMonday="
                + LocalDate.of(2024, 2, 28).with(
                    TemporalAdjusters.next(DayOfWeek.MONDAY)));
        System.out.println("withField="
                + feb.with(ChronoField.DAY_OF_MONTH, 1));
        System.out.println("plusUnit="
                + feb.plus(2, ChronoUnit.WEEKS));

        LocalDate base = LocalDate.of(2024, 2, 28);
        System.out.println("period="
                + base.plus(Period.ofDays(3)));
        System.out.println("minusDays="
                + LocalDate.of(2024, 3, 2).minusDays(3));

        LocalTime evening = LocalTime.of(23, 45);
        System.out.println("timePlus="
                + evening.plusMinutes(30));
        System.out.println("timeWith="
                + evening.withHour(9));
        System.out.println("timeStill=" + evening);

        LocalDateTime late =
                LocalDateTime.of(2024, 2, 28, 23, 30);
        System.out.println("dateTimePlus="
                + late.plusHours(2));
        System.out.println("dateTimeWith="
                + late.withHour(8).withMinute(0));
        System.out.println("dateTimeMinus="
                + late.minusDays(1));
        System.out.println("duration="
                + late.plus(Duration.ofMinutes(90)));
        System.out.println("dateTimeStill=" + late);

        LocalDate endOfFebruary = base.plusMonths(1)
                .withDayOfMonth(1).minusDays(1);
        System.out.println("chained=" + endOfFebruary);

        try {
            leapDay.withDayOfMonth(31);
        } catch (DateTimeException ex) {
            System.out.println("invalidDay="
                    + ex.getClass().getSimpleName());
        }

        try {
            leapDay.plus(Duration.ofHours(24));
        } catch (UnsupportedTemporalTypeException ex) {
            System.out.println("unsupportedUnit="
                    + ex.getClass().getSimpleName());
        }

        System.out.println("equalValues="
                + leapDay.equals(LocalDate.parse("2024-02-29")));

        List<LocalDate> days = IntStream.range(0, 3)
                .parallel()
                .mapToObj(leapDay::plusDays)
                .collect(Collectors.toList());
        System.out.println("parallelDays=" + days);
        System.out.println("originalAfterParallel=" + leapDay);
    }
}
~~~

Compile/run:

~~~bash
javac -encoding UTF-8 LocalDateTimeTransformDemo.java
java LocalDateTimeTransformDemo
~~~

**Expected output:**

~~~text
jan=2024-01-31
plusMonth=2024-02-29
withMonth=2024-02-29
twiceOneMonth=2024-03-29
directTwoMonths=2024-03-31
janStill=2024-01-31
plusYear=2025-02-28
withYear=2025-02-28
lastFebruary=2024-02-29
nextMonday=2024-03-04
withField=2024-02-01
plusUnit=2024-02-29
period=2024-03-02
minusDays=2024-02-28
timePlus=00:15
timeWith=09:45
timeStill=23:45
dateTimePlus=2024-02-29T01:30
dateTimeWith=2024-02-28T08:00
dateTimeMinus=2024-02-27T23:30
duration=2024-02-29T01:00
dateTimeStill=2024-02-28T23:30
chained=2024-02-29
invalidDay=DateTimeException
unsupportedUnit=UnsupportedTemporalTypeException
equalValues=true
parallelDays=[2024-02-29, 2024-03-01, 2024-03-02]
originalAfterParallel=2024-02-29
~~~

### Explaining Easily Misunderstood Lines

1. **`plusMonth` and `withMonth` both yield Feb 29** starting from Jan 31 in a leap year, yet the first **adds a month** while the second **sets month = 2**; they only happen to match for this input.
2. **`twiceOneMonth=2024-03-29`** differs from **`directTwoMonths=2024-03-31`** because the first addition clamped day 31 down to 29.
3. **`plusYear` and `withYear`** pick 2025-02-28 when moving from 2024-02-29.
4. **`nextMonday`** is 2024-03-04 because 2024-02-28 is a Wednesday.
5. **`timePlus=00:15`** says nothing about the date; **`dateTimePlus=2024-02-29T01:30`** includes the date and therefore reflects crossing midnight.
6. **`invalidDay`** exercises `withDayOfMonth(31)` on February, which has no day 31. **`unsupportedUnit`** shows `LocalDate` does not accept a `Duration` measured in hours/seconds.
7. **`parallelDays`** is built from `IntStream.range`, which has an encounter order; `Collectors.toList()` preserves source order even when computation executes in parallel. This demonstrates using immutable `LocalDate` values in a mapper; it does not make any external mutable state thread-safe.
8. `janStill`, `dateTimeStill`, and `originalAfterParallel` confirm the original date/time objects are unchanged.

## 11. Errors and Exceptions to Handle Properly

### 11.1. `DateTimeException` from Invalid Date/Time Fields

~~~java
LocalDate.of(2023, 2, 29);      // Not a leap year.
LocalDate.of(2024, 2, 29)
    .withDayOfMonth(31);         // February has no day 31.
LocalTime.of(24, 0);             // Valid hours are 0..23.
~~~

The lines above are **anti-examples** and will throw `DateTimeException` if executed; this is not a runnable program. Certain month/year adjustments clamp days when needed, yet explicitly requesting a nonexistent date/time must not be assumed to clamp.

### 11.2. `UnsupportedTemporalTypeException` from Wrong Unit/Field

~~~java
LocalDate date = LocalDate.of(2024, 2, 29);

// Invalid because LocalDate has no time of day:
date.plus(2, ChronoUnit.HOURS);
date.with(ChronoField.HOUR_OF_DAY, 9);
~~~

This illustrates errors if executed. Choose `LocalDateTime` when logic truly needs date and time, or `LocalTime` when only time is needed. Do not equate `Temporal` with "every field/unit is valid".

### 11.3. Range Overflow and Extreme Negative Numbers

`LocalDate` has a bounded year range, and `long` values used as amounts also have bounds. `LocalDate.MAX.plusDays(1)` cannot form a valid date; the operation can throw `DateTimeException` or `ArithmeticException` depending on the situation. Use checked arithmetic, validate inputs, and catch exceptions at appropriate boundaries; never use `try/catch` to mask every temporal error into an arbitrary fallback date.

If amounts come from untrusted input, validate bounds, prevent excessive additions, and define what happens when a deadline cannot be computed.

### 11.4. Forgetting to Use the Returned Value

~~~java
LocalDate d = LocalDate.of(2024, 2, 28);
d.plusDays(1);
System.out.println(d); // Still 2024-02-28.
~~~

This is the most frequent mistake when switching from mutable date APIs to `java.time`. Correct: `d = d.plusDays(1)` or directly `return d.plusDays(1)`.

### 11.5. Comparing by Reference Instead of Value

`a == b` may fail to reflect "same date". `LocalDate`, `LocalTime`, and `LocalDateTime` are value-based; compare with `equals` or temporal order methods. Never use date/time objects as synchronization monitors relying on identity.

### 11.6. Adding Months in Billing Schedules Without Defining a Clamp Policy

`2024-01-31.plusMonths(1)` gives Feb 29. If you keep adding to that result, day 29 propagates into subsequent months. If requirements demand "end of every month" or "day N if present, otherwise end of month", design the rule explicitly and test across multiple leap years.

### 11.7. Wrong Date/Time Type When Computing Elapsed Hours

`LocalDateTime.plusHours(24)` computes on a local calendar/clock without DST rules. If business logic measures 24 real elapsed hours across a DST region, perform the addition/comparison on `Instant` or `ZonedDateTime` with the proper zone, and test how calendar days differ from elapsed hours.

## 12. Using Immutable Objects Across Threads: Know the Scope

The core local classes in `java.time` are **immutable and thread-safe**. One `LocalDate` can be passed to many tasks, each calling `plusDays` or `withDayOfMonth` to get its own value, without synchronization protecting the `LocalDate` instance itself.

However, a **reference variable** holding a `LocalDate` can still be updated unsafely across threads:

~~~java
// Anti-example of class design:
private LocalDate current = LocalDate.of(2024, 1, 1);

void nextDay() {
    current = current.plusDays(1); // Not atomic if multiple threads call it.
}
~~~

Multiple threads can read the old value concurrently and overwrite each other's updates, losing an increment. If shared updates are genuinely needed, use `AtomicReference<LocalDate>`, locking, or a design without shared mutable references, e.g.:

~~~java
AtomicReference<LocalDate> current =
    new AtomicReference<>(LocalDate.of(2024, 1, 1));

current.updateAndGet(day -> day.plusDays(1));
~~~

This is an illustration requiring `import java.util.concurrent.atomic.AtomicReference`. The callback to `updateAndGet` may execute **multiple times under contention**, so it must be pure without side effects like sending emails or debiting accounts. `plusDays(1)` on `LocalDate` is an appropriate pure value transformation.

Similarly, a mutable `List<LocalDate>` is not thread-safe for concurrent adds/removals even though its `LocalDate` elements are immutable. Separate the safety of the **value object** from the safety of the **container/reference**.

## 13. Business Practices: Due Dates, Appointments, and Recurring Schedules

### 13.1. Due Date 14 Days Later

~~~java
LocalDate issued = LocalDate.of(2024, 5, 10);
LocalDate due = issued.plusDays(14);

// issued = 2024-05-10
// due    = 2024-05-24
~~~

Clear, easy to test, with no manual conversion from days to milliseconds or manual numeric field addition.

### 13.2. Reminder Three Days Before Due Date

~~~java
LocalDate reminder = due.minusDays(3);
// If due = 2024-05-24, reminder = 2024-05-21.
~~~

This assumes `due` was computed in the same scope. Do not confuse `minusDays(3)` with "three business days": skipping weekends/holidays requires an explicit **business calendar**; `LocalDate.minusDays` steps by ISO calendar days and knows nothing about holidays.

### 13.3. Fixed Appointment Time Within a Day

~~~java
LocalDate date = LocalDate.of(2024, 5, 10);
LocalTime desiredTime = LocalTime.of(9, 30);

LocalDateTime appointment = date.atTime(desiredTime);
// 2024-05-10T09:30

LocalDateTime moved = appointment.withHour(10);
// 2024-05-10T10:30
~~~

`withHour(10)` changes only the hour, keeping minute 30. To move to 10:00, use `withHour(10).withMinute(0)`.

### 13.4. End-of-Month Deadlines and Recurring Cycles

~~~java
LocalDate reference = LocalDate.of(2024, 4, 12);

LocalDate monthEnd =
    reference.with(TemporalAdjusters.lastDayOfMonth());
// 2024-04-30
~~~

`with(lastDayOfMonth())` expresses an end-of-month policy clearly. For recurring schedules using anchors and custom rules, store the **anchor** and compute each period from the anchor or apply the appropriate end-of-month adjuster, avoiding accidental drift from cumulative clamping.

### 13.5. When You Need "Now" Date and Time

`LocalDate.now()` / `LocalDateTime.now()` depend on the system clock and default zone in some overloads. For stable tests, use `Clock.fixed` and inject `Clock` into business logic. That API principle remains current: "current instant" is separate from `plus/with/minus` transformations on a known value.

## 14. Pre-Use Checklist

1. Is the object `LocalDate`, `LocalTime`, or `LocalDateTime`? Does the type contain all fields needed for the operation?
2. Do you want to **set a field** (`with`), **add an amount** (`plus`), or **subtract an amount** (`minus`)?
3. Did you **keep the return value**, or accidentally call it and discard the result?
4. Did you distinguish **immutable values** from **reassignable reference variables**?
5. When using `with(ChronoField, ...)` or `plus(ChronoUnit, ...)`, is the field/unit supported by that type?
6. Did you check end-of-month rules, leap years, and the difference between `withMonth` and `plusMonths`?
7. When adding months repeatedly, did you intentionally add **step by step** or compute from the **original anchor**? Could clamping cause schedule drift?
8. Could a nonexistent day be requested, e.g. `withDayOfMonth(31)` in February, requiring `DateTimeException` handling?
9. Are you using `Period` properly for years/months/days and `Duration` properly for hours/minutes/seconds?
10. Are you computing times across DST or converting zones? If so, do not treat `LocalDateTime` as a zoned instant.
11. Are you using `equals` for value equality and avoiding `==`/identity?
12. If multiple threads share and update a `LocalDate` variable, are you protecting the **reference/update** rather than relying solely on element immutability?
13. Do unit tests cover start/end of month, 28/29/30/31-day months, leap years, crossing midnight, negative numbers, and unsupported fields?

**Conclusion:** `with` sets **field values / calendar adjustments**, `plus` adds an amount, and `minus` subtracts an amount. On `LocalDate`, `LocalTime`, and `LocalDateTime`, these operations **return a semantically immutable value** without modifying the original object. Using return values properly, validating dates, understanding end-of-month clamping, and choosing the right temporal type/semantics remain essential skills in modern Java.

## Official Documentation

- [Oracle Java SE 25 — LocalDate: with/plus/minus, end-of-month handling, and leap years](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html)
- [Oracle Java SE 25 — LocalTime: withHour, plusMinutes, wrapping across midnight](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalTime.html)
- [Oracle Java SE 25 — LocalDateTime: plusHours/with and local date-time components](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDateTime.html)
- [Oracle Java SE 25 — TemporalAdjusters: lastDayOfMonth, next/nextOrSame](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/TemporalAdjusters.html)
- [Oracle Java SE 25 — ChronoUnit and ChronoField](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/package-summary.html)
- [Oracle Java SE 25 — Period and Duration](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/package-summary.html)

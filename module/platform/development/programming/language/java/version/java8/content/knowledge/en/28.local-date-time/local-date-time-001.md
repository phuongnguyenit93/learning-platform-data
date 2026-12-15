# LocalDate and Timezone-Free Dates in Java

**Topic:** Java 8 → Local Date and Time → LocalDate and timezone-free dates.

**java.time.LocalDate** represents **a date in the ISO-8601 calendar**, consisting of **year, month, and day**. It **does not contain hours, minutes, seconds, a UTC offset, a time zone (ZoneId), or an absolute point in time (Instant)**. Therefore, the same value **2026-01-02** can represent a birth date, an appointment date, an invoice date, or the start date of a period — yet **a timestamp cannot be inferred** from this value alone.

LocalDate was introduced with the **java.time** API in Java 8 and remains the modern choice for **date-only** data. The examples in this article use **Java 17+** so that **List.of(...)**, **record**, or **Stream.toList()** can be used where convenient; **LocalDate** itself does not require Java 17.

**Core takeaway:** LocalDate is a **timezone-free date**, yet **computing today's date from a clock** or **converting an Instant to a local date** **must consider a time zone**. These two facts do not contradict each other.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences among **LocalDate**, **LocalTime**, **LocalDateTime**, **ZonedDateTime**, **OffsetDateTime**, and **Instant**.
2. Create LocalDate instances with **of(...)**, **parse(...)**, **ofEpochDay(...)**, and obtain the current date with **now(...)** while controlling ZoneId/Clock.
3. Read the year, month, day of month, and day of week; handle leap years and invalid dates.
4. Use **plusDays**, **minusDays**, **plusMonths**, **plusYears**, and **with(...)** without assuming the original object is mutated.
5. Distinguish between **the number of days between two dates**, a calendar **Period** of years/months/days, and a timeline **Duration**.
6. Parse and format dates in ISO or custom formats using **DateTimeFormatter** and **ResolverStyle.STRICT**.
7. Understand how to combine **LocalDate + time + ZoneId** to produce a **ZonedDateTime/Instant**, including daylight saving time (DST) risks.
8. Choose LocalDate for date-only business problems, avoiding off-by-one-day bugs across storage, APIs, or time-zone conversions.

## 2. Mental Model: Calendar Dates Differ from Absolute Instants

Compare the following:

~~~text
LocalDate
2026-01-02
  └── Year / month / day in the ISO calendar
      No time, offset, zone, or timestamp.

LocalDateTime
2026-01-02T09:30:00
  └── Local date and time; no zone/offset yet.

ZonedDateTime
2026-01-02T09:30+07:00[Asia/Ho_Chi_Minh]
  └── Date, time, zone ID, and offset resolved according to zone rules.

OffsetDateTime
2026-01-02T09:30+07:00
  └── Date, time, and offset; carries no region ZoneId.

Instant
2026-01-02T02:30:00Z
  └── A point on the UTC timeline.
~~~

The values above are merely **illustrations of different types**; a local date-time value alone cannot deduce an offset without zone rules.

| Type | What does it hold? | When to use? |
|---|---|---|
| **LocalDate** | ISO year/month/day | Birthdays, due dates, delivery dates, effective dates |
| **LocalTime** | Hour/minute/second, no date/zone | Opening hours on a local wall clock |
| **LocalDateTime** | Local date + time, no zone | Local appointments **when the zone is managed separately** |
| **ZonedDateTime** | Date and time attached to a **ZoneId** with a resolved offset | Appointments at a location with time-zone rules |
| **OffsetDateTime** | Date and time + offset | Timestamp data with a UTC offset, when region rules are not needed |
| **Instant** | Absolute point on the UTC timeline | Logs, audits, events, exact start/end timestamps |

**Business example:** A person born on **1998-07-15** — this is a LocalDate. You should not arbitrarily attach **00:00 UTC** to a birth date and then convert zones, because when displayed in a region with a negative offset, it could become **1998-07-14**. A birth date itself is not an Instant.

Conversely, an event occurring at **2026-01-01T23:30:00Z** is an Instant. In UTC it is **2026-01-01**, whereas in **Asia/Ho_Chi_Minh** it is already **2026-01-02**. If you want to extract the **local date of the event**, you must specify a zone.

### 2.1. Which Calendar Does LocalDate Use?

**LocalDate** uses the **ISO-8601 calendar system** based on Java's **proleptic Gregorian** model, even for historical years before the Gregorian calendar was actually adopted. It does not automatically switch to lunar, Buddhist, or other calendars based on the user's **Locale**.

**Locale** can change how a LocalDate is **displayed**; **ZoneId** can be used when **determining a date from an instant**; the three year/month/day fields stored in LocalDate remain fields of the ISO calendar.

## 3. Creating LocalDate: of, parse, ofEpochDay

Common ways:

~~~java
LocalDate a = LocalDate.of(2024, 2, 29);
LocalDate b = LocalDate.of(2024, Month.FEBRUARY, 29);
LocalDate c = LocalDate.parse("2024-02-29");

LocalDate epochDate = LocalDate.ofEpochDay(0);
~~~

This is an **illustrative snippet**; it requires importing **java.time.LocalDate** and **java.time.Month**.

- **of(year, month, day)** requires three valid components in the ISO calendar.
- **of(year, Month, day)** lets you use the **Month** enum instead of an integer month.
- **parse(text)** reads the **ISO local date** format by default, typically **yyyy-MM-dd** for modern years such as 2024 (for example **2024-02-29**).
- **ofEpochDay(0)** creates **1970-01-01** from the number of **calendar days** counted from the epoch; it does **not** mean the object contains an Instant.
- **LocalDate.EPOCH** is the constant for **1970-01-01**; it can be used instead of **ofEpochDay(0)** where appropriate.

**Do not write** **LocalDate.of(2025, 2, 29)** expecting Java to automatically convert it to 2025-03-01. February 29, 2025 does not exist; the factory throws **DateTimeException**. Parsing the corresponding text throws **DateTimeParseException**.

### 3.1. Complete Example: Information About a Date

Save as **LocalDateBasicsDemo.java**:

~~~java
import java.time.LocalDate;
import java.time.Month;

public class LocalDateBasicsDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.of(2024, Month.FEBRUARY, 29);
        LocalDate parsed = LocalDate.parse("2024-02-29");

        System.out.println("date=" + date);
        System.out.println("same=" + date.equals(parsed));
        System.out.println("year=" + date.getYear());
        System.out.println("month=" + date.getMonth());
        System.out.println("monthValue=" + date.getMonthValue());
        System.out.println("day=" + date.getDayOfMonth());
        System.out.println("dayOfYear=" + date.getDayOfYear());
        System.out.println("dayOfWeek=" + date.getDayOfWeek());
        System.out.println("leap=" + date.isLeapYear());
        System.out.println("monthLength=" + date.lengthOfMonth());
        System.out.println("epoch=" + LocalDate.EPOCH);
    }
}
~~~

Compile/run:

~~~bash
javac -encoding UTF-8 LocalDateBasicsDemo.java
java LocalDateBasicsDemo
~~~

**Stdout:**

~~~text
date=2024-02-29
same=true
year=2024
month=FEBRUARY
monthValue=2
day=29
dayOfYear=60
dayOfWeek=THURSDAY
leap=true
monthLength=29
epoch=1970-01-01
~~~

**Explanation:**

- **getMonth()** returns the enum **Month.FEBRUARY**, whereas **getMonthValue()** returns the number **2**.
- **getDayOfYear()** is the **60th** day of 2024: 31 days in January + 29 days in February.
- **getDayOfWeek()** returns the enum **THURSDAY**. According to Java's enum, **getValue()** numbers **MONDAY=1 ... SUNDAY=7**, which differs from the convention of some other libraries or calendars.
- **isLeapYear()** and **lengthOfMonth()** return calendar data and do not depend on a zone.
- **equals(...)** compares LocalDate values, not object reference identity.

## 4. LocalDate Is Immutable, Thread-Safe, and Value-Based

**LocalDate is immutable**: there are no setters to update the year, month, or day fields of an existing instance. Methods such as **plusDays(...)**, **minusMonths(...)**, **withYear(...)**, and **withDayOfMonth(...)** return **a resulting LocalDate** without modifying the original object.

~~~java
LocalDate original = LocalDate.of(2026, 1, 1);

original.plusDays(1);
System.out.println(original); // 2026-01-01

LocalDate next = original.plusDays(1);
System.out.println(next);     // 2026-01-02
~~~

This is an **illustrative snippet**; it requires importing LocalDate.

**Common mistake:**

~~~java
// WRONG if you intend to update the variable:
date.plusDays(7); // The returned value is discarded.
~~~

**Correct:**

~~~java
date = date.plusDays(7);
~~~

A new date value can be reassigned to the **variable**, while **the old LocalDate object remains unchanged**. Immutability makes passing dates across classes, threads, and caches easier to reason about.

**LocalDate is a value-based class.** Do not use **==** to check whether two dates are equal; use **equals()** or **isEqual()**. Avoid using a LocalDate instance as a synchronization lock such as **synchronized(date)**; object identity is not part of the value contract to rely upon.

## 5. Getting the Current Date: now(), now(ZoneId), now(Clock)

This is very important because the article title says **"timezone-free"**.

### 5.1. LocalDate Has No Zone, Yet "Today" Needs a Zone

Three overloads:

~~~java
LocalDate systemToday = LocalDate.now();
LocalDate todayInZone = LocalDate.now(
        ZoneId.of("Asia/Ho_Chi_Minh")
);
LocalDate todayFromClock = LocalDate.now(clock);
~~~

This is an **illustrative snippet**; it requires importing **LocalDate/ZoneId**, with a `clock` variable of type **Clock** declared appropriately.

- **now()** uses the **system clock and the JVM's default time zone**.
- **now(ZoneId)** uses the **system clock in the specified zone**.
- **now(Clock)** uses the **provided Clock**, including both the clock's instant and zone; well suited for unit testing and dependency injection.
- The result of all three is still a **LocalDate carrying no zone**. The zone is only a **parameter for determining the date** at the moment the clock is read.

**Why can the current date differ?** At the same Instant near midnight, different zones may fall on two different calendar dates. If an application serves users across multiple countries, **LocalDate.now()** depending on the server zone may not match what "user's today" means.

### 5.2. A Fixed Clock Keeps Tests Independent of Execution Time

Save as **LocalDateClockDemo.java**:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;

public class LocalDateClockDemo {
    public static void main(String[] args) {
        Instant fixedInstant =
                Instant.parse("2026-01-01T23:30:00Z");

        Clock vietnamClock = Clock.fixed(
                fixedInstant,
                ZoneId.of("Asia/Ho_Chi_Minh")
        );

        Clock utcClock = Clock.fixed(
                fixedInstant,
                ZoneOffset.UTC
        );

        System.out.println("vietnamToday="
                + LocalDate.now(vietnamClock));

        System.out.println("utcToday="
                + LocalDate.now(utcClock));
    }
}
~~~

~~~bash
javac -encoding UTF-8 LocalDateClockDemo.java
java LocalDateClockDemo
~~~

**Stdout:**

~~~text
vietnamToday=2026-01-02
utcToday=2026-01-01
~~~

This is the **same Instant**. With the Vietnam zone, it is already January 2; with UTC, it is still January 1. The returned LocalDate does not store the zone, yet the zone determined the **Instant → calendar date** conversion.

**In tests**, inject **Clock** instead of asserting **LocalDate.now()** against a fixed date. A service can accept Clock via its constructor and call **LocalDate.now(clock)**, preventing unit tests from failing when run near midnight.

**Note:** **now(ZoneId)** still reads the real system clock, so it specifies the zone but does **not** provide test determinism. Use **now(Clock)** when you need to control the instant.

## 6. Formatting and Parsing: ISO, DateTimeFormatter, Invalid Data

### 6.1. Using ISO Format by Default

~~~java
LocalDate day = LocalDate.parse("2024-02-29");
String serialized = day.toString();
// serialized.equals("2024-02-29") is true
~~~

This is an illustrative snippet.

When storing data or exchanging it via APIs as date-only, an **ISO local date string** such as **"2024-02-29"** is unambiguous because **it has no time or timezone**. However, years outside the four-digit range have an extended ISO representation; do not assume every LocalDate always has a string length of exactly 10 characters.

**LocalDate.parse(...)** does not arbitrarily interpret text like **"29/02/2024"** without an appropriate formatter. And a string like **"2024-02-29T00:00:00"** is a date-time, not the default ISO LocalDate format.

### 6.2. Custom Formatter and STRICT Parsing

Save as **LocalDateParsingDemo.java**:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;

public class LocalDateParsingDemo {
    public static void main(String[] args) {
        DateTimeFormatter format =
                DateTimeFormatter.ofPattern("dd/MM/uuuu")
                        .withResolverStyle(ResolverStyle.STRICT);

        LocalDate date = LocalDate.parse(
                "29/02/2024",
                format
        );

        System.out.println("parsed=" + date);
        System.out.println("formatted=" + date.format(format));

        try {
            LocalDate.parse("29/02/2025", format);
        } catch (DateTimeParseException exception) {
            System.out.println(
                    "invalid=DateTimeParseException");
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 LocalDateParsingDemo.java
java LocalDateParsingDemo
~~~

**Stdout:**

~~~text
parsed=2024-02-29
formatted=29/02/2024
invalid=DateTimeParseException
~~~

**Meaning:**

- **dd** is the two-digit day of month, **MM** is the two-digit month, and **uuuu** is the **proleptic year**.
- **ResolverStyle.STRICT** ensures the date exists in the parsed month and year; **29/02/2025** is rejected rather than silently adjusted to another date.
- **DateTimeFormatter** is immutable and thread-safe, so it can be reused when its configuration is fixed.
- **parse(...)** throws **DateTimeParseException** when text is invalid; handle input errors at the API or UI boundary.

### 6.3. yyyy, uuuu, and YYYY Are Different

In DateTimeFormatter patterns:

| Pattern | Meaning | Notes |
|---|---|---|
| **uuuu** | Proleptic year | Commonly used with STRICT parsing for ISO LocalDate |
| **yyyy** | Year-of-era | With STRICT parsing, may require an era or additional resolution |
| **YYYY** | Week-based-year | **Not a regular calendar year**; can differ near the start/end of the year |
| **MM** | Numeric month | Used with day/month/year |
| **mm** | Minute | **Do not** substitute for MM |
| **dd** | Day of month | Distinct from day of year |

**Do not use "YYYY-MM-dd" to format regular calendar dates.** The week-based-year can differ from the calendar year on days at the end or beginning of a year, depending on week/locale rules. If you want an ISO date, prefer **DateTimeFormatter.ISO_LOCAL_DATE** or **LocalDate.toString()**.

When displaying to users, you can choose a specific **Locale** to format month/weekday names, but **Locale does not add a time zone** to LocalDate.

## 7. Leap Years, Month Lengths, and End of Month

**isLeapYear()** checks leap years according to the ISO (Gregorian) calendar:

- A year divisible by 4 is usually a leap year.
- A year divisible by 100 is not a leap year, unless it is also divisible by 400.
- Therefore **2000** is a leap year; **1900** is not; **2024** is a leap year, **2025** is not.

~~~java
LocalDate leap = LocalDate.of(2024, 2, 29);

System.out.println(leap.isLeapYear());   // true
System.out.println(leap.lengthOfMonth()); // 29
System.out.println(leap.lengthOfYear());  // 366
~~~

This is an illustrative snippet; it requires importing LocalDate.

**Do not hard-code February as having 28 days.** Use **lengthOfMonth()**, or **YearMonth.lengthOfMonth()** when business logic only needs a year-month structure. To find the last day of the month for a LocalDate:

~~~java
LocalDate lastDay = LocalDate.of(2024, 2, 10)
        .with(TemporalAdjusters.lastDayOfMonth());

// lastDay == 2024-02-29
~~~

This illustrative snippet requires importing **LocalDate** and **TemporalAdjusters**. It expresses intent clearly and avoids writing February rules manually.

### 7.1. Invalid Dates Are Errors, Not Auto-Normalized

~~~java
// Fails at runtime:
LocalDate invalid = LocalDate.of(2025, 2, 29);
~~~

**DateTimeException** indicates a nonexistent date. In certain cases, **plusMonths/plusYears** may adjust the end of the month to produce a valid date — that is a **calendar addition rule**, not a factory accepting any input date.

## 8. Adding and Subtracting Dates: plusDays, plusMonths, plusYears

LocalDate supports:

~~~java
LocalDate nextDay = date.plusDays(1);
LocalDate previousWeek = date.minusWeeks(1);
LocalDate nextMonth = date.plusMonths(1);
LocalDate previousYear = date.minusYears(1);
~~~

These are illustrative snippets, assuming `date` is a previously declared LocalDate.

**plusDays(1)** advances by one **calendar** day; it does not mean "advance by exactly 24 hours in a time zone". **plusWeeks(1)** is equivalent to advancing 7 calendar days. **plusMonths(1)** advances by one calendar month and has an adjustment rule if that day of the month does not exist in the target month.

### 8.1. End-of-Month Rule

Example:

~~~text
2024-01-31 + 1 month = 2024-02-29
2025-01-31 + 1 month = 2025-02-28
2024-02-29 + 1 year  = 2025-02-28
~~~

**Why?** If the target month or year has no corresponding day, Java adjusts to the **last valid day** of the target month. This is defined behavior, not a bug.

**Be careful with chained operations:**

~~~text
2024-01-31.plusMonths(1) = 2024-02-29
2024-02-29.plusMonths(1) = 2024-03-29

However:
2024-01-31.plusMonths(2) = 2024-03-31
~~~

That is, **adding one month twice** is not necessarily equal to **adding two months once** when an end-of-month date is adjusted. If business rules want "the last day of every month", **keep the end-of-month rule explicit** or use **YearMonth.atEndOfMonth()**, rather than calling `plusMonths` repeatedly on an already clipped date.

### 8.2. Complete Runnable Example on Calendar Arithmetic

Save as **LocalDateArithmeticDemo.java**:

~~~java
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.Period;
import java.time.temporal.ChronoUnit;
import java.time.temporal.TemporalAdjusters;

public class LocalDateArithmeticDemo {
    public static void main(String[] args) {
        LocalDate januaryEnd = LocalDate.of(2024, 1, 31);
        LocalDate februaryEnd = januaryEnd.plusMonths(1);

        System.out.println("afterMonth=" + februaryEnd);
        System.out.println("afterYear="
                + LocalDate.of(2024, 2, 29).plusYears(1));

        LocalDate from = LocalDate.of(2024, 2, 28);
        LocalDate to = LocalDate.of(2024, 3, 1);

        System.out.println("days="
                + ChronoUnit.DAYS.between(from, to));
        System.out.println("period="
                + Period.between(januaryEnd, februaryEnd));

        LocalDate lastFebruary =
                LocalDate.of(2024, 2, 10).with(
                        TemporalAdjusters.lastDayOfMonth());

        LocalDate nextMonday =
                LocalDate.of(2026, 1, 2).with(
                        TemporalAdjusters.nextOrSame(
                                DayOfWeek.MONDAY));

        System.out.println("lastFebruary=" + lastFebruary);
        System.out.println("nextMonday=" + nextMonday);
        System.out.println("original=" + januaryEnd);
    }
}
~~~

~~~bash
javac -encoding UTF-8 LocalDateArithmeticDemo.java
java LocalDateArithmeticDemo
~~~

**Stdout:**

~~~text
afterMonth=2024-02-29
afterYear=2025-02-28
days=2
period=P29D
lastFebruary=2024-02-29
nextMonday=2026-01-05
original=2024-01-31
~~~

**Analysis:** The first LocalDate remains January 31 because it is immutable. **Period.between(2024-01-31, 2024-02-29)** produces **P29D**, not P1M, because of how Period splits months and days between two dates. **plusMonths(1)** and **Period.between(...)** serve different purposes and should not be treated as exact inverses in all end-of-month cases.

## 9. Period and Actual Calendar Days Are Two Different Measurements

Given two LocalDates, we can ask two questions:

1. **How many calendar days apart are they?** Use **ChronoUnit.DAYS.between(start, end)** or **start.until(end, ChronoUnit.DAYS)**.
2. **What is the difference in year/month/day components?** Use **Period.between(start, end)**.

Example:

~~~java
LocalDate a = LocalDate.of(2024, 2, 28);
LocalDate b = LocalDate.of(2024, 3, 1);

long days = ChronoUnit.DAYS.between(a, b); // 2
Period period = Period.between(a, b);      // P2D
~~~

This is an illustrative snippet. Because 2024 has February 29, February 28 to March 1 is **two calendar days**, not one.

### 9.1. Period Is a Calendar Amount, Duration Is Elapsed Time

| Type/Calculation | Meaning | Example |
|---|---|---|
| **ChronoUnit.DAYS.between(LocalDate, LocalDate)** | Number of calendar days between two dates | 2 |
| **Period.between(LocalDate, LocalDate)** | Calendar amount in years/months/days | P2D |
| **Duration.between(Instant, Instant)** | Actual hours/minutes/seconds on the timeline | PT23H |
| **LocalDate.plusMonths(1)** | Calendar month addition rule | Jan 31 → end of Feb if needed |

**Do not use Duration instead of Period to compute "one calendar month".** Months have 28, 29, 30, or 31 days; Duration is a time length and does not represent a calendar month in the business sense.

**Do not use Period to count the exact number of seconds or hours elapsed.** LocalDate has no start-of-day instant in a zone; therefore it cannot answer "how many actual hours have passed".

### 9.2. Date Ranges Should Use [startInclusive, endExclusive)

In calendar calculations, a clear convention is **start-inclusive, end-exclusive**:

~~~text
[startInclusive, endExclusive)

[2024-02-28, 2024-03-01)

Included: 2024-02-28, 2024-02-29
Excluded: 2024-03-01
Day count: 2
~~~

Membership check:

~~~java
boolean contains =
        !day.isBefore(startInclusive)
                && day.isBefore(endExclusive);
~~~

This is an illustrative snippet with three previously declared LocalDate variables. Representing ranges as **[start,end)** lets adjacent periods abut without overlapping boundaries and makes **ChronoUnit.DAYS.between(start,end)** easy to use.

If business logic uses **endInclusive**, specify it explicitly instead of silently applying an end-exclusive range formula to an inclusive range.

## 10. Comparing LocalDate: equals, isBefore, isAfter, isEqual

Common operations:

~~~java
LocalDate a = LocalDate.of(2026, 1, 2);
LocalDate b = LocalDate.of(2026, 1, 5);

boolean earlier = a.isBefore(b);     // true
boolean later = a.isAfter(b);        // false
boolean same = a.isEqual(b);         // false
int order = a.compareTo(b);          // negative
~~~

This is an illustrative snippet.

- **isBefore/isAfter** express before/after relationships by calendar date.
- **isEqual** returns true if two dates have the same value on the epoch-day axis; for **two ISO LocalDates**, the result matches equals.
- **equals** compares LocalDate objects by value and should be used when checking equality.
- **compareTo** returns negative/0/positive; do not rely on a specific negative constant like -1.
- **Do not use ==** to conclude two dates have the same value because LocalDate is a value-based object.

A LocalDate cannot answer **"did this date occur before that Instant?"** unless you choose how to map the date to a time span using a **ZoneId** and a time-of-day policy.

## 11. Adjusting by Day of Week and End of Month

**TemporalAdjusters** provides common calendar rules:

~~~java
LocalDate date = LocalDate.of(2026, 1, 2); // Friday

LocalDate nextMonday = date.with(
        TemporalAdjusters.nextOrSame(DayOfWeek.MONDAY));

LocalDate monthEnd = date.with(
        TemporalAdjusters.lastDayOfMonth());
~~~

This is an illustrative snippet; it requires importing **DayOfWeek**, **LocalDate**, and **TemporalAdjusters**.

**nextOrSame(MONDAY)** gives the nearest Monday **not before** `date`. If `date` is already Monday, the result is `date` itself; if you want the **Monday after `date`**, use **TemporalAdjusters.next(MONDAY)**.

**lastDayOfMonth()** avoids having to manually check leap-year February or the number of days in each month.

### 11.1. Use YearMonth When the Problem Only Needs a Month

If you are computing "the last day of month N", you can use:

~~~java
YearMonth month = YearMonth.of(2024, 2);
LocalDate lastDay = month.atEndOfMonth();

// lastDay == 2024-02-29
~~~

This illustrative snippet requires importing **YearMonth** and **LocalDate**. **YearMonth** is the right choice when the initial data only has year and month, rather than temporarily setting day 1 and computing from there.

## 12. Iterating Over a Calendar Date Range

When you need a list of all dates in a range, Java provides **LocalDate.datesUntil(...)** starting in **Java 9**; on Java 17+ it can be used directly:

Save as **LocalDateRangeDemo.java**:

~~~java
import java.time.LocalDate;
import java.util.List;

public class LocalDateRangeDemo {
    public static void main(String[] args) {
        LocalDate start = LocalDate.of(2024, 2, 27);
        LocalDate endExclusive = LocalDate.of(2024, 3, 2);

        List<LocalDate> days = start
                .datesUntil(endExclusive)
                .toList();

        System.out.println("days=" + days);
        System.out.println("count=" + days.size());
    }
}
~~~

~~~bash
javac -encoding UTF-8 LocalDateRangeDemo.java
java LocalDateRangeDemo
~~~

**Stdout:**

~~~text
days=[2024-02-27, 2024-02-28, 2024-02-29, 2024-03-01]
count=4
~~~

The sequence includes the **start date** and **excludes the end date**, matching the **[start,end)** range convention.

**datesUntil** is not part of the original Java 8 API; it was added in Java 9. If maintaining strict Java 8 code, you can loop from the start date and call **plusDays(1)** while **isBefore(endExclusive)** remains true. On modern JDKs, **datesUntil** is the clear choice.

**Beware of very long date ranges:** Do not collect millions of days into a List just because `datesUntil` exists; the stream can process one day at a time, or you can use a more optimized query/calculation for your problem.

## 13. LocalDate and ZoneId: From a Date to an Instant

LocalDate itself does not carry a ZoneId. To interpret a date as **the start-of-day instant at a location**, you must provide a **zone**:

~~~java
LocalDate date = LocalDate.of(2026, 1, 2);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime start = date.atStartOfDay(zone);
Instant instant = start.toInstant();
~~~

This is an illustrative snippet; it requires importing **LocalDate**, **ZoneId**, **ZonedDateTime**, and **Instant**.

**Meaning:**

1. **date** is only **2026-01-02**, with no time yet.
2. **zone** specifies which time-zone rules apply.
3. **atStartOfDay(zone)** finds the **earliest valid start-of-day instant** under the zone rules and returns a ZonedDateTime.
4. **toInstant()** converts it to an absolute point on the UTC timeline.

**You cannot call date.toInstant() directly** because LocalDate does not have enough information to determine an Instant.

### 13.1. atStartOfDay() and atStartOfDay(zone) Are Different

| Call | Return type | Meaning |
|---|---|---|
| **date.atStartOfDay()** | **LocalDateTime** | Combines the date with **00:00** at the calendar level, **without** a zone |
| **date.atStartOfDay(zone)** | **ZonedDateTime** | Earliest valid start of day according to **zone rules** |
| **date.atTime(LocalTime.of(9,0))** | **LocalDateTime** | Combines the date with **09:00** yet still **without** a zone |
| **date.atTime(time).atZone(zone)** | **ZonedDateTime** | Resolves local date-time according to zone rules |

**Caution:** **atStartOfDay(zone)** is not always **00:00**. In some zones with a DST/offset jump at midnight, **00:00 may not exist**. The API picks the earliest valid time on that date under the active rules. When there is an overlap, the API selects the earlier offset per its contract. In a gap, the result is adjusted past the gap. Do not blindly attach **00:00 UTC** to represent "everyone's start of day".

### 13.2. One Instant Can Become Two Different LocalDates

Save as **LocalDateZoneDemo.java**:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;

public class LocalDateZoneDemo {
    public static void main(String[] args) {
        Instant event =
                Instant.parse("2026-01-01T23:30:00Z");

        LocalDate utcDate = event.atZone(
                ZoneOffset.UTC).toLocalDate();

        LocalDate vietnamDate = event.atZone(
                ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();

        System.out.println("utcDate=" + utcDate);
        System.out.println("vietnamDate=" + vietnamDate);

        LocalDate date = LocalDate.of(2026, 1, 2);

        Instant vietnamStart = date
                .atStartOfDay(
                        ZoneId.of("Asia/Ho_Chi_Minh"))
                .toInstant();

        System.out.println("vietnamStartUTC=" + vietnamStart);
    }
}
~~~

~~~bash
javac -encoding UTF-8 LocalDateZoneDemo.java
java LocalDateZoneDemo
~~~

**Stdout:**

~~~text
utcDate=2026-01-01
vietnamDate=2026-01-02
vietnamStartUTC=2026-01-01T17:00:00Z
~~~

**Explanation:** Start of day on 2026-01-02 in Vietnam (UTC+07 at the example time) corresponds to **17:00 UTC on 2026-01-01**. LocalDate is still **2026-01-02**; the start-of-day Instant has date **2026-01-01 in UTC**.

**Prefer a region ZoneId** such as **Asia/Ho_Chi_Minh** when business logic is tied to a location, rather than hard-coding the **+07:00** offset for all historical/future data. Region zone rules can change over time and are updated in the JDK's timezone data.

## 14. A Calendar Day Is Not Necessarily 24 Hours Long

A subtle mistake is assuming **one LocalDate day always corresponds to Duration.ofHours(24)** when converted to an Instant. In zones with **daylight saving time**, a calendar day can be **23 hours** or **25 hours** long.

For example, in **America/New_York** under 2024 DST rules:

- On **2024-03-10**, the spring transition occurs, so the span from start of this day to start of the next day is **23 real hours**.
- On **2024-11-03**, the autumn transition occurs, so the span from start of this day to start of the next day is **25 real hours**.
- In both cases, **ChronoUnit.DAYS.between(localDate, localDate.plusDays(1)) == 1**.

Save as **LocalDateDstDemo.java**:

~~~java
import java.time.Duration;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;

public class LocalDateDstDemo {
    static long hoursInCalendarDay(
            LocalDate date,
            ZoneId zone) {

        return Duration.between(
                date.atStartOfDay(zone).toInstant(),
                date.plusDays(1).atStartOfDay(zone).toInstant()
        ).toHours();
    }

    public static void main(String[] args) {
        ZoneId newYork = ZoneId.of("America/New_York");

        LocalDate spring = LocalDate.of(2024, 3, 10);
        LocalDate autumn = LocalDate.of(2024, 11, 3);

        System.out.println("springHours="
                + hoursInCalendarDay(spring, newYork));

        System.out.println("autumnHours="
                + hoursInCalendarDay(autumn, newYork));

        System.out.println("calendarDays="
                + ChronoUnit.DAYS.between(
                        spring,
                        spring.plusDays(1)));
    }
}
~~~

~~~bash
javac -encoding UTF-8 LocalDateDstDemo.java
java LocalDateDstDemo
~~~

**Stdout with 2024 historical New York zone rules:**

~~~text
springHours=23
autumnHours=25
calendarDays=1
~~~

**Lesson:** If an order must expire at the **end of the day in the user's region**, determine the **end date** and **ZoneId**, then convert the date boundary to an Instant following the rules. Do not blindly take an Instant and add **86,400 seconds** for every "next day" in every zone.

**Specifically:** An offset is not a region ZoneId. **ZoneOffset.of("+07:00")** is only a fixed offset, whereas **ZoneId.of("America/New_York")** is tied to historical/DST rules, so a day's length can differ from 24 hours.

## 15. Business Example: Effective Date Range [start, end)

Suppose a promotion is valid by **calendar date**, not by an exact timestamp: starting **2024-02-28** and ending **before 2024-03-02**.

Requirements:

- **Feb 28**, **Feb 29**, and **Mar 1** are considered within the period.
- **Mar 2** is not in the period.
- The number of days is **3** because 2024 has Feb 29.
- If start is not before end, do not create an empty/inverted range from invalid input (this is the example's business rule).

Save as **LocalDateBusinessDemo.java**:

~~~java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Objects;

public class LocalDateBusinessDemo {
    record Window(
            LocalDate startInclusive,
            LocalDate endExclusive) {

        Window {
            Objects.requireNonNull(startInclusive);
            Objects.requireNonNull(endExclusive);

            if (!startInclusive.isBefore(endExclusive)) {
                throw new IllegalArgumentException(
                        "start must be before end");
            }
        }

        boolean contains(LocalDate date) {
            Objects.requireNonNull(date);

            return !date.isBefore(startInclusive)
                    && date.isBefore(endExclusive);
        }

        long lengthInCalendarDays() {
            return ChronoUnit.DAYS.between(
                    startInclusive,
                    endExclusive);
        }
    }

    public static void main(String[] args) {
        Window promotion = new Window(
                LocalDate.of(2024, 2, 28),
                LocalDate.of(2024, 3, 2)
        );

        System.out.println("days="
                + promotion.lengthInCalendarDays());

        System.out.println("feb28="
                + promotion.contains(LocalDate.of(2024, 2, 28)));

        System.out.println("feb29="
                + promotion.contains(LocalDate.of(2024, 2, 29)));

        System.out.println("march2="
                + promotion.contains(LocalDate.of(2024, 3, 2)));
    }
}
~~~

~~~bash
javac -encoding UTF-8 LocalDateBusinessDemo.java
java LocalDateBusinessDemo
~~~

**Stdout:**

~~~text
days=3
feb28=true
feb29=true
march2=false
~~~

**Explanation:** A **Window** stores two LocalDates to describe a **calendar-date rule**, without specifying where the user is or what hour it starts. The **contains** method only compares dates in the ISO calendar.

If the promotion has a limit like "expires at exactly 00:00 Vietnam time", then the system must specify **ZoneId.of("Asia/Ho_Chi_Minh")** and convert `endExclusive` to an **Instant** using zone rules. **Date-only windows** and **timestamp windows** must be chosen according to the business contract, not substituted for one another automatically.

### 15.1. Birthdays, Anniversaries, and Delivery Dates

**Birthdays:** Store a **LocalDate** for the birth date. Do not attach UTC midnight and convert zones just to display a date.

**Invoice date:** If an invoice uses a fixed accounting date, store a separate LocalDate for that date. The **record creation time** (audit) should still be an independent **Instant**.

**Expected delivery date:** LocalDate expresses the delivery date on the agreed location's calendar. If delivery time and location are needed, the model can use LocalDate + LocalTime + ZoneId or ZonedDateTime.

**Payment due date:** Agree on whether "due by end of day X" is **end-inclusive** or **end-exclusive**, in which zone, and at what time boundary. LocalDate stores the date value well, but does not by itself decide an "overdue" policy at an Instant.

## 16. Storage, API Exchange, and Databases

### 16.1. JSON or REST: Passing Truly Date-Only Dates

For an API using calendar dates, simple fields can be:

~~~json
{
  "birthday": "1998-07-15",
  "invoiceDate": "2026-01-02"
}
~~~

This is **illustrative JSON**, with no offset or `Z` character attached because the values are **date-only**. If the API uses a serializer library, explicitly configure the **LocalDate** type and ISO format; automatic behavior depends on the library/configuration, not something java.time "pushes" into JSON by itself.

**Do not turn** **"2026-01-02"** into **"2026-01-02T00:00:00Z"** to send over an API as if the two meant the same thing. The second string represents **a specific UTC instant** (if parsed as an Instant), which may display as a different date in another zone.

### 16.2. SQL DATE Is Not Equivalent to TIMESTAMP

When targeting a **SQL DATE** column in the sense of a **calendar date** and the driver supports JDBC 4.2 mappings, LocalDate can be used:

~~~java
// Illustrative snippet; statement is a PreparedStatement.
statement.setObject(1, LocalDate.of(2026, 1, 2));

// Illustrative snippet; resultSet is a ResultSet.
LocalDate date = resultSet.getObject(
        "invoice_date",
        LocalDate.class
);
~~~

Check the **level of JDBC 4.2/driver support**, column type, and how the ORM library maps it. Do not assume every database handles date/timestamp/zone identically.

**Choose data types by semantics:**

| Data | Typically suitable Java type |
|---|---|
| Birth date, effective date | **LocalDate** |
| Time of day, no date | **LocalTime** |
| Event creation time in audit | **Instant** |
| Meeting schedule in a region zone | **ZonedDateTime**, or store LocalDateTime + ZoneId per contract |
| Accounting date in the organization's zone | **LocalDate** for the accounting date; manage date source/zone separately |

**Avoid storing date-only values as epoch milliseconds** if business rules do not require a timestamp. Epoch milliseconds represent an instant; there is no unique conversion from a date to milliseconds without a zone and time.

### 16.3. Data from External Systems

When receiving a date from elsewhere, ask first: is this field a **calendar date** or a **timestamp**?

- If the text is genuinely **ISO date-only**, use **LocalDate.parse(...)**.
- If it is an **Instant** with UTC or an offset, parse it into Instant/OffsetDateTime and then **choose a ZoneId** to obtain a LocalDate.
- If it is a **LocalDateTime** without a zone, do not assume it is UTC. Supply the zone per contract.
- If it is a date in a **non-ISO calendar**, use an appropriate calendar model and conversion rules rather than forcing it into LocalDate and hoping it is right.

## 17. Common Mistakes When Working with LocalDate

### Mistake 1 — Treating LocalDate as a Timestamp

~~~java
LocalDate birthday = LocalDate.of(1998, 7, 15);
// birthday contains no time or Instant.
~~~

**Fix:** use LocalDate for birth dates; if an event instant is needed, use Instant or a date-time type with a zone/offset.

### Mistake 2 — Blindly Applying UTC Midnight to Every Date

~~~java
// Only right if business logic intentionally picks UTC start of day:
Instant utcMidnight = date.atStartOfDay(
        ZoneOffset.UTC).toInstant();
~~~

If the date belongs to a user's local calendar, use the **appropriate ZoneId** instead of defaulting to UTC. For users at negative UTC offsets, UTC midnight may fall on the previous day.

### Mistake 3 — Using LocalDate.now() on a Multi-Region Server Without a Zone

~~~java
LocalDate today = LocalDate.now();
~~~

**now() depends on the JVM's default ZoneId**. Some production environments set the default zone to UTC; "today" for the user's business context may differ. Use **now(userZone)** or **now(injectedClock)** as required.

### Mistake 4 — Tests Depending on the Current Date/Time

~~~java
// Unstable test:
assert LocalDate.now().equals(LocalDate.of(2026, 1, 2));
~~~

Use **Clock.fixed(...)** with an explicit Instant and ZoneId to create a testable "today".

### Mistake 5 — Forgetting LocalDate Is Immutable

~~~java
LocalDate deadline = LocalDate.of(2026, 1, 2);
deadline.plusDays(7); // deadline does not change.
~~~

Assign the returned value: **deadline = deadline.plusDays(7)**.

### Mistake 6 — Using == Instead of equals

~~~java
LocalDate a = LocalDate.parse("2024-02-29");
LocalDate b = LocalDate.of(2024, 2, 29);

// Correct: a.equals(b)
// Do not rely on a == b.
~~~

LocalDate is **value-based**.

### Mistake 7 — Confusing Adding One Month with Adding 30 Days

~~~java
LocalDate a = LocalDate.of(2024, 1, 31);

LocalDate oneMonth = a.plusMonths(1); // 2024-02-29
LocalDate thirtyDays = a.plusDays(30); // 2024-03-01
~~~

These use **30 calendar days** and **one calendar month**, which are two different rules. Renewal policies must be clearly defined.

### Mistake 8 — Failing to Account for End-of-Month Adjustment

**Jan 31 + 1 month** can become **Feb 28 or Feb 29**, so adding another month will not necessarily return to the 31st. For recurring end-of-month business rules, use an explicit end-of-month rule.

### Mistake 9 — Using Pattern YYYY-MM-dd

**YYYY** is the **week-based-year**, not the regular calendar year; it can change years at week boundaries. Use **uuuu-MM-dd**, an ISO formatter, or **LocalDate.toString()**.

### Mistake 10 — Treating Period and Duration as the Same

**Period** represents calendar years/months/days; **Duration** measures seconds/nanos on the timeline. A DST day can be 23 or 25 hours long; consecutive LocalDates remain one calendar day apart.

### Mistake 11 — Adding 24 Hours to Get "Tomorrow"

~~~java
// Can be wrong for local dates in a zone with DST:
Instant tomorrow = todayStart.plus(
        Duration.ofHours(24));
~~~

To get the next day's boundary in a zone, compute **date.plusDays(1).atStartOfDay(zone).toInstant()**.

### Mistake 12 — Parsing Invalid Dates with an Overly Permissive Formatter

A default formatter created by **ofPattern(...)** may use **ResolverStyle.SMART**, leading to adjusting some date values. When input must match an exact day of the month, choose **ResolverStyle.STRICT** with the appropriate **uuuu** pattern.

### Mistake 13 — Trying to Mutate "LocalDate's Time Zone"

LocalDate **does not store a time zone**. **date.atStartOfDay(zone)** returns a **new ZonedDateTime**; it does not update LocalDate to "attach a zone". If you need to store both date/time and zone, store the appropriate type/fields.

### Mistake 14 — Using UTC Dates for Local-Time Business Logic

At the same Instant, the UTC date might be Jan 1 while in Vietnam it is Jan 2. If business logic computes delivery or registration dates locally, choose the right ZoneId **before extracting LocalDate**.

### Mistake 15 — Assuming Locale Month/Day Names Change the Calendar

Formatting with a Locale can change how month/day names are displayed. **LocalDate remains the ISO calendar** and does not turn into a different calendar system.

### Mistake 16 — Using LocalDate When an Event Requires an Exact Time

If a system needs "expires at 17:00 on Dec 31 in New York", storing only **LocalDate.of(...,12,31)** is missing information. You need **LocalTime and ZoneId**, along with DST/gap/overlap policies if applicable.

## 18. Data Model Design and Testing Checklist

### 18.1. Before Choosing LocalDate

Answer:

- Is the data a **calendar date** or a **point on the timeline**?
- Does this date belong to the **ISO calendar** or another calendar system?
- If "today" must be computed, **whose ZoneId** governs it?
- If converting to an Instant is needed, **what time of day** and **which ZoneId**?
- How is the date range defined for **start/end inclusivity**?
- Does "one month later" mean a **calendar month**, **30 days**, or the **end of the month**?
- Can inputs contain **leap days**, **invalid dates**, or missing values?
- Does the API/database store **date-only** or a timestamp?
- Can tests use **Clock.fixed** to avoid depending on real time?

### 18.2. Test Cases to Include

1. **Valid creation:** 2024-02-29, 2025-02-28, 2000-02-29.
2. **Invalid creation:** 2025-02-29, month 13, day 32.
3. **End of month:** Jan 31 `plusMonths(1)` in leap and common years.
4. **Object immutability:** calling `plusDays` without assignment does not change the value.
5. **STRICT parsing:** invalid dates must be rejected.
6. **Two different zones:** the same Instant near midnight can yield two different LocalDates.
7. **Fixed clock:** "today" does not depend on when tests run.
8. **DST:** the difference between two day boundaries may not be 24 hours.
9. **Date range:** `[start,end)` rule, start-inclusive/end-exclusive, leap year.
10. **Null/untrusted input:** handled appropriately at the API boundary.
11. **Persistence:** do not mistakenly convert date-only to a UTC timestamp.
12. **Range bounds:** do not add/change years beyond LocalDate's supported range.
13. **Comparison:** `isBefore`/`isAfter`/`equals` compare values properly without using object identity.
14. **Monthly recurrence:** the end-of-month rule is not lost across iterations.

### 18.3. Notes on Value Range

LocalDate supports a far wider year range than 0000–9999, but systems outside Java (SQL drivers, JSON schemas, web apps) may restrict dates. When integrating, determine the valid range of the entire system; do not assume that because Java can construct a date, every other component can store or display it.

## 19. Self-Check Exercises

**Question 1.** Can LocalDate **2026-01-02** convert itself into a unique Instant? Why or why not?

**Question 2.** Does **LocalDate.now()** depend on a time zone? Does that cause the created LocalDate to carry a ZoneId?

**Question 3.** What is the result of **LocalDate.of(2024,1,31).plusMonths(1)**?

**Question 4.** What is the result of **LocalDate.of(2024,2,29).plusYears(1)**?

**Question 5.** From **2024-02-28** to **2024-03-01**, what is **ChronoUnit.DAYS.between(...)**?

**Question 6.** Why does **Period.between(2024-01-31,2024-02-29)** not necessarily return P1M?

**Question 7.** After calling **deadline.plusDays(1)** without assigning the result, does `deadline` change?

**Question 8.** Is the string **29/02/2025** valid with **dd/MM/uuuu** and **ResolverStyle.STRICT**?

**Question 9.** For the same Instant **2026-01-01T23:30:00Z**, what are the dates in UTC and **Asia/Ho_Chi_Minh**, respectively?

**Question 10.** How does **date.atStartOfDay()** differ from **date.atStartOfDay(zone)** in return type and semantics?

**Question 11.** Are two consecutive LocalDates always 24 real hours apart in every zone? Give a counterexample.

**Question 12.** To store a user's **birth date** across time zones, should you use LocalDate or force the birth date into a UTC midnight Instant?

**Question 13.** If a promotion is valid in **[2024-02-28, 2024-03-02)**, is March 2 included? How many days are there?

**Question 14.** When parsing a calendar year with STRICT, is **uuuu** or **YYYY** the right choice for a standard ISO date-only pattern?

**Question 15.** To list dates from start up to before end in Java 17, which API should be used? Has that API existed since Java 8?

### Answers

1. **No.** You need a **time and a ZoneId/offset along with conversion rules** to determine an Instant.
2. **Yes**, because `now()` reads the clock in the **JVM's default ZoneId**; **no**, the resulting LocalDate still carries no zone.
3. **2024-02-29**, because the last day of the target month is adjusted to remain valid.
4. **2025-02-28**.
5. **2 calendar days**, because 2024 is a leap year.
6. Because **Period.between** expresses the year/month/day difference according to Period's splitting rules; for this pair it is **P29D**, whereas `plusMonths(1)` has an end-of-month clipping rule.
7. **Unchanged**, LocalDate is immutable; you must assign the returned value.
8. **No**, parsing throws **DateTimeParseException**.
9. **UTC: 2026-01-01**; **Asia/Ho_Chi_Minh: 2026-01-02**.
10. The no-argument version returns a **LocalDateTime at 00:00 with no zone**; the version with a zone returns a **ZonedDateTime at the valid start of day under zone rules**, which might not be exactly 00:00.
11. **No.** DST days in New York such as 2024-03-10 are **23 hours** long, or 2024-11-03 is **25 hours** long.
12. **LocalDate**, to preserve the exact calendar birth date and avoid off-by-one-day risks when converting time zones.
13. **March 2 is not included**; it consists of **Feb 28, Feb 29, Mar 1**, totaling **3 days**.
14. **uuuu** (or the **ISO_LOCAL_DATE** formatter). **YYYY** is the week-based-year, which can differ from the calendar year.
15. **LocalDate.datesUntil(endExclusive)** (which can be collected with `toList` in Java 17); **datesUntil was added in Java 9**.

## 20. Summary

**LocalDate** is the standard type for representing an **ISO calendar date without time or time zone**. It is **immutable** and well suited for birth dates, effective dates, invoice dates, payment dates, or calendar date ranges.

Principles to remember:

- **LocalDate is not an Instant.** Determining a point in time requires a time of day and a ZoneId/offset according to the business contract.
- **now() needs a zone to determine "today".** Choose **now(ZoneId)** when the zone is known; use **now(Clock)** for repeatable tests.
- **plusDays/plusMonths/plusYears return a new object**, and adding months applies an end-of-month adjustment rule.
- **DateTimeFormatter.ISO_LOCAL_DATE** fits date-only exchange; for custom formats consider **uuuu**, **MM**, and **ResolverStyle.STRICT**.
- **ChronoUnit.DAYS** counts calendar days; **Period** describes months/years/days; **Duration** measures elapsed time on the timeline.
- **DST means a local day can be 23 or 25 hours long**; use **atStartOfDay(zone)** and **date.plusDays(1)** to construct calendar boundaries rather than assuming every day is 86,400 seconds.
- **Store date-only values as date-only**, without forcing them into timestamps if business logic does not require it.

### Official Documentation (Still Applicable in Modern Java)

- [LocalDate — Java SE 26: ISO date, now, parse, arithmetic, atStartOfDay, and immutable semantics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html)
- [Clock — Java SE 26: fixed, system, zone, and testability](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html)
- [ZoneId — Java SE 26: region IDs and zone rules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html)
- [DateTimeFormatter — Java SE 26: ISO_LOCAL_DATE, patterns, and parsing](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [ResolverStyle — Java SE 26: STRICT/SMART/LENIENT](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/ResolverStyle.html)
- [Period — Java SE 26: date-based amount](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Period.html)
- [Duration — Java SE 26: time-based amount](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html)
- [TemporalAdjusters — Java SE 26: lastDayOfMonth, nextOrSame](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/TemporalAdjusters.html)

# ISO-8601 Formatting for Time Intervals in Java

**Topic:** Java 8 → Time Intervals → ISO-8601 Formatting.

**ISO-8601** is a standard convention for representing dates, times, points in time, time amounts, and intervals as structured text. In modern Java, the two central classes for **time amounts** are:

- **java.time.Period:** time amounts in **calendar years, months, and days**.
- **java.time.Duration:** time amounts in **seconds and nanoseconds**, suited for timeouts, elapsed time, and timeline arithmetic.

Two strings that are very easy to confuse:

~~~text
P1M   = 1 calendar month   (Period)
PT1M  = 1 minute           (Duration)
~~~

Just one letter **T** changes the meaning of **M**. Similarly, **P1D** is accepted in Java by both **Period.parse** and **Duration.parse**, yet one uses a **calendar day** while the other interprets it as **24 fixed hours**. The two calculations can yield different results when applied across a daylight saving time (DST) transition day.

The APIs discussed remain in active use in modern Java. The standalone examples run on **Java 17+**, while the core APIs **Period**, **Duration**, **LocalDate**, **Instant**, **ZonedDateTime**, and **DateTimeFormatter** have all existed since Java 8.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Read the **P...T...** structure and recognize the units **Y, M, W, D, H, M, S**.
2. Distinguish **P1M**, **PT1M**, **P1D**, **PT24H**, and calendar vs. elapsed duration semantics.
3. Parse and format using **Period.parse**, **Duration.parse**, and **toString()**.
4. Know the boundaries of Java's parser support relative to general ISO-8601 representations.
5. Explain why `toString` can turn **P2W** into **P14D**, or **P2D** into **PT48H**.
6. Compute the end date of a calendar term and the expiration instant of a Duration.
7. Avoid errors when working with varying month lengths, leap days, and DST.
8. Distinguish a **time amount** from an **interval with two boundaries**.
9. Validate and handle invalid strings or out-of-range values.
10. Design clear API contracts when passing time amounts between systems.

## 2. ISO Date, Date-Time, Duration, and Interval Are Four Different Data Types

| Information Type | Example | Meaning |
|---|---|---|
| **Date** | **2026-01-02** | A date in the ISO calendar |
| **Local date-time** | **2026-01-02T09:30:00** | Date and time, without offset or zone |
| **Offset date-time** | **2026-01-02T09:30:00+07:00** | Date-time with offset, enough to identify an Instant |
| **Instant** | **2026-01-02T02:30:00Z** | A point on the timeline |
| **Temporal amount** | **P1M**, **PT15M**, **P2DT3H** | An amount of time |
| **Interval** | **2026-01-01/2026-02-01** | A span bounded by endpoints |

**P1M** does not tell you when the term starts. From it alone, you cannot deduce an ending timestamp or an exact number of seconds. Starting from 2024-01-31, adding one calendar month lands on 2024-02-29; starting from 2025-01-31, the result is 2025-02-28.

**PT15M** carries no start point either, yet it has a fixed length of **900 seconds**. Once you have a starting `Instant`, adding the `Duration` produces an ending `Instant`.

**Interval** is a different concept: it has start/end boundaries. Standard `java.time` does not provide a general-purpose `Interval` class that parses every ISO interval syntax; applications typically model `start` and `end` with `LocalDate`, `Instant`, or another appropriate type.

## 3. Structure of P...T... Notation

The general pattern commonly used to describe ISO-8601 time amounts:

~~~text
P[n]Y[n]M[n]W[n]DT[n]H[n]M[n]S
│   │   │   │   │  │   │   │   │
│   │   │   │   │  │   │   │   └── Seconds
│   │   │   │   │  │   │   └────── Minutes
│   │   │   │   │  │   └────────── Hours
│   │   │   │   │  └────────────── Time portion starting after T
│   │   │   │   └───────────────── Days
│   │   │   └───────────────────── Weeks
│   │   └───────────────────────── Months
│   └───────────────────────────── Years
└───────────────────────────────── P: begins the time amount
~~~

This is a **diagram for reading units**, not a promise that every combination is valid in every ISO-8601 variant or parsed by Java. In particular, **week-based** representations have special rules in ISO-8601 and must not be mixed arbitrarily with other units when a receiver enforces strict compliance.

| Symbol | Position | Meaning |
|---|---|---|
| **P** | Start of string | Begins the time amount |
| **Y** | Before T | Years — calendar years |
| **M** | Before T | Months — calendar months |
| **W** | Before T | Weeks — weeks |
| **D** | Before T | Days — days |
| **T** | Between sections | Begins the hours/minutes/seconds section |
| **H** | After T | Hours — hours |
| **M** | After T | Minutes — minutes |
| **S** | After T | Seconds — seconds |
| **.** | In seconds part | Decimal separator, as in PT0.125S |

Common examples:

~~~text
P3Y            3 calendar years
P2M            2 calendar months
P2W            2 weeks
P10D           10 days
PT3H           3 hours
PT15M          15 minutes
PT45S          45 seconds
PT1H30M        1 hour 30 minutes
PT0.125S       0.125 seconds
P2DT3H4M       2 days + 3 hours + 4 minutes
P1Y2M3D        1 year + 2 months + 3 days
~~~

### 3.1. One Letter M, Two Meanings

~~~text
P1M        M appears before T → MONTH
PT1M       M appears after T  → MINUTE
P1Y2M      1 year 2 months
PT1H2M     1 hour 2 minutes
~~~

Do not use conditions like **text.endsWith("M")** to determine the unit. A parser must understand both the position and structure of the token.

### 3.2. Without T, There Is No Hours/Minutes/Seconds Part

In time-amount syntax, **T** is not a timezone symbol. It separates calendar units from time-of-day units. Whenever hours/minutes/seconds are present, the part after `T` must have content.

~~~text
PT15M    valid: 15 minutes
PT       insufficient content
P        insufficient content
~~~

The **T in a date-time** like **2026-01-02T09:30** plays a different role: separating date from time. Never mistake such a date-time for a time amount.

## 4. Period: Calendar Years, Months, and Days

**java.time.Period** is a **date-based** type with three fields:

~~~java
Period calendar = Period.parse("P1Y2M3D");

int years = calendar.getYears();
int months = calendar.getMonths();
int days = calendar.getDays();
~~~

This is an illustrative snippet; requires `import java.time.Period`.

The result has `years=1`, `months=2`, `days=3`. **Period does not store hours/minutes/seconds**. Common methods:

- **Period.ofYears(n)**, **ofMonths(n)**, **ofDays(n)**, **ofWeeks(n)**.
- **Period.of(years, months, days)**.
- **Period.parse(text)** and **toString()**.
- **Period.between(LocalDate start, LocalDate end)**.
- **plus(...)**, **minus(...)**, **multipliedBy(...)**, **negated()**.
- **normalized()** and **toTotalMonths()**.

**Period is immutable and thread-safe**. Arithmetic operations return a new `Period`; they do not mutate the old object.

### 4.1. One Calendar Month Has No Fixed Seconds Count

~~~java
LocalDate date = LocalDate.of(2024, 1, 31);
LocalDate next = date.plus(Period.parse("P1M"));

// next == 2024-02-29
~~~

This is an illustrative snippet requiring `LocalDate`/`Period` imports. If using the year 2025, the result will be **2025-02-28**.

**P1M cannot be universally converted into PT720H**. Months can be 28, 29, 30, or 31 days long; when a regional time zone is involved, the seconds between a date-time and the same time next month can also be affected by DST.

### 4.2. Weeks in Period

~~~java
Period weeks = Period.parse("P2W");

// weeks.toString() == "P14D"
// weeks.getDays() == 14
~~~

Java **converts weeks into days at seven days per week** when parsing. `Period` does not store a separate `weeks` field. Therefore **`toString` does not preserve the letter `W`**.

**Distinguishing the ISO standard from Java's parser:** Java `Period.parse` accepts combinations of weeks with years/months/days that some strict ISO-8601 profiles disallow. If a receiving API requires strict ISO, enforce explicit syntax constraints.

### 4.3. Period Normalization

~~~java
Period raw = Period.ofMonths(15);
Period normalized = raw.normalized();

// raw.toString()        == "P15M"
// normalized.toString() == "P1Y3M"
// raw.equals(normalized) == false
// raw.toTotalMonths()   == 15
~~~

**normalized() only converts months into years/months**. It does not convert days into months because month day counts are not fixed. **toTotalMonths()** calculates `years×12 + months` and **ignores the `days` part**.

**Period.equals compares fields** without auto-normalizing first, so `P15M` and `P1Y3M` are unequal at the object level despite having the same total months.

## 5. Complete Program: Period.parse and toString

Save as **IsoPeriodDemo.java**:

~~~java
import java.time.LocalDate;
import java.time.Period;

public class IsoPeriodDemo {
    public static void main(String[] args) {
        Period amount = Period.parse("P1Y2M3D");
        Period weeks = Period.parse("P2W");
        Period months = Period.ofMonths(15);

        System.out.println("period=" + amount);
        System.out.println("years=" + amount.getYears());
        System.out.println("months=" + amount.getMonths());
        System.out.println("days=" + amount.getDays());

        System.out.println("weeks=" + weeks);
        System.out.println("weekDays=" + weeks.getDays());

        System.out.println("raw=" + months);
        System.out.println("normalized=" + months.normalized());
        System.out.println("totalMonths=" + months.toTotalMonths());

        LocalDate januaryEnd = LocalDate.of(2024, 1, 31);
        LocalDate afterOneMonth =
                januaryEnd.plus(Period.parse("P1M"));

        System.out.println("afterOneMonth=" + afterOneMonth);
        System.out.println("original=" + januaryEnd);
    }
}
~~~

~~~bash
javac -encoding UTF-8 IsoPeriodDemo.java
java IsoPeriodDemo
~~~

**Stdout:**

~~~text
period=P1Y2M3D
years=1
months=2
days=3
weeks=P14D
weekDays=14
raw=P15M
normalized=P1Y3M
totalMonths=15
afterOneMonth=2024-02-29
original=2024-01-31
~~~

**Explanation:** `Period` keeps calendar components. When adding `P1M` to the end of January, Java clamps to the last valid day of February. The original `LocalDate` is unchanged. `P2W` prints back as `P14D` because `Period` stores day counts rather than a separate week count.

## 6. Duration: Seconds and Nanoseconds

**java.time.Duration** is a **time-based** type. It represents a length with two components—**seconds/nanos**—suitable for:

- 30-second timeouts.
- Access sessions valid for 15 minutes.
- Processing SLAs under two hours.
- Actual elapsed time between two `Instant`s.
- Adding a fixed number of hours along the timeline.

Pattern commonly accepted by the parser:

~~~text
PnDTnHnMn.nS
~~~

Examples:

~~~java
Duration timeout = Duration.parse("PT15M");
Duration elapsed = Duration.parse("PT1H30M");
Duration twoDays = Duration.parse("P2D");
Duration fraction = Duration.parse("PT0.125S");
~~~

This is an illustrative snippet; requires importing `Duration`.

**The `D` unit in Duration is always a fixed 24 hours**. Thus `P2D` corresponds to exactly 48 hours, not two civil days with DST in a region.

### 6.1. Duration.parse Rejects Calendar Months/Years

~~~java
Duration.parse("P1Y"); // DateTimeParseException
Duration.parse("P1M"); // DateTimeParseException
Duration.parse("P1W"); // DateTimeParseException
~~~

These lines intentionally show error cases:

- Years/months do not have a fixed number of seconds.
- `Duration.parse` does not support the `W` week syntax of `Period.parse`.
- To represent one minute, write **PT1M**, not `P1M`.

### 6.2. Fractional Seconds

~~~java
Duration fractional = Duration.parse("PT0.125S");

// fractional.getSeconds() == 0
// fractional.getNano()    == 125_000_000
~~~

Java `Duration.parse` supports fractional seconds up to **9 digits** (nanosecond resolution) and accepts either a period or a comma as the decimal separator. When designing JSON/APIs, prefer one clear canonical representation, typically using a dot (**.**).

**Do not confuse nanosecond representational capability with actual clock or database resolution**. A system that only stores milliseconds will drop nanoseconds smaller than 1 ms.

### 6.3. Duration.toString Normalizes Days into Hours

~~~java
Duration.parse("P2D").toString(); // "PT48H"
Duration.parse("PT90S").toString(); // "PT1M30S"
Duration.ZERO.toString();          // "PT0S"
~~~

`Duration` does not retain a "calendar days" count inside the object; it stores `seconds/nanos`. Therefore, printing **P2D** back as **PT48H** is right by Java's design.

## 7. Complete Program: Duration ISO

Save as **IsoDurationDemo.java**:

~~~java
import java.time.Duration;

public class IsoDurationDemo {
    public static void main(String[] args) {
        Duration mixed = Duration.parse("P2DT3H4M");
        Duration ninety = Duration.parse("PT90S");
        Duration fraction = Duration.parse("PT0.125S");

        System.out.println("mixed=" + mixed);
        System.out.println("mixedSeconds=" + mixed.getSeconds());
        System.out.println("ninety=" + ninety);
        System.out.println("fraction=" + fraction);
        System.out.println("fractionNanos=" + fraction.getNano());

        System.out.println("twoDays=" + Duration.ofDays(2));
        System.out.println("zero=" + Duration.ZERO);
        System.out.println("minute=" + Duration.parse("PT1M"));
    }
}
~~~

~~~bash
javac -encoding UTF-8 IsoDurationDemo.java
java IsoDurationDemo
~~~

**Stdout:**

~~~text
mixed=PT51H4M
mixedSeconds=183840
ninety=PT1M30S
fraction=PT0.125S
fractionNanos=125000000
twoDays=PT48H
zero=PT0S
minute=PT1M
~~~

**Arithmetic explanation:** `P2DT3H4M = 2×86,400 + 3×3,600 + 4×60` = **183,840 seconds**. On `toString`, the days portion folds into hours: `48+3 = 51`, giving **PT51H4M**.

**PT90S** has the same value as **PT1M30S** and prints in the latter form. Never compare two time amounts by comparing raw strings directly.

## 8. Comparison Table: Period vs. Duration

| Criterion | Period | Duration |
|---|---|---|
| Model | Date-based | Time-based |
| Stored fields | Years, months, days | Seconds, nanoseconds |
| Common strings | P1Y2M3D, P2W | PT1H30M, P2DT3H |
| Zero | P0D | PT0S |
| Parser | Period.parse(...) | Duration.parse(...) |
| Has calendar months/years? | Yes | No |
| Has hours/minutes/seconds? | No | Yes |
| ISO weeks | P2W becomes P14D | Rejects W |
| One day | Calendar day when applied to date/time | 86,400 seconds |
| Used with | LocalDate, ZonedDateTime | Instant, ZonedDateTime |
| Use cases | Calendar renewals, monthly terms | Timeouts, elapsed time |
| toString | Based on calendar fields | Hours/minutes/seconds; folds D into hours |

**Do not force-convert a month/year Period into a Duration** using a fixed ratio. To find the real `Duration` between two points created with a `Period`, you need **a start point and a `ZoneId`** to create two `Instant`s, then measure `Duration.between`.

Conversely, do not take a `Duration` of 2,592,000 seconds and call it "one month" when business logic specifies calendar-date renewals.

## 9. Same P1D, Different Behavior Under DST

**Period.parse("P1D")** and **Duration.parse("P1D")** both parse the string successfully, yet carry different semantics.

New York transitions from `-05:00` to `-04:00` on **2024-03-10**. Starting from **12:00 on 2024-03-09**:

- Adding a **Period P1D**: same clock time **12:00 on Mar 10**, only **23 real hours** away.
- Adding a **Duration P1D**: advances exactly **24 hours**, corresponding to **13:00 on Mar 10**.

Save as **IsoDstDemo.java**:

~~~java
import java.time.Duration;
import java.time.Period;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class IsoDstDemo {
    public static void main(String[] args) {
        ZoneId newYork = ZoneId.of("America/New_York");

        ZonedDateTime before = ZonedDateTime.of(
                2024, 3, 9, 12, 0, 0, 0, newYork);

        ZonedDateTime byCalendar =
                before.plus(Period.parse("P1D"));

        ZonedDateTime bySeconds =
                before.plus(Duration.parse("P1D"));

        System.out.println("before=" + before);
        System.out.println("calendar=" + byCalendar);
        System.out.println("duration=" + bySeconds);

        System.out.println("calendarHours="
                + Duration.between(
                        before.toInstant(),
                        byCalendar.toInstant()).toHours());

        System.out.println("durationHours="
                + Duration.between(
                        before.toInstant(),
                        bySeconds.toInstant()).toHours());
    }
}
~~~

~~~bash
javac -encoding UTF-8 IsoDstDemo.java
java IsoDstDemo
~~~

**Stdout:**

~~~text
before=2024-03-09T12:00-05:00[America/New_York]
calendar=2024-03-10T12:00-04:00[America/New_York]
duration=2024-03-10T13:00-04:00[America/New_York]
calendarHours=23
durationHours=24
~~~

**Explanation:** `Period` applies arithmetic **by local calendar day**, whereas `Duration` performs exact seconds/nanos addition on the timeline. If the target date lands in a gap/overlap, `ZonedDateTime` must also apply offset-resolution rules. In international business logic, you cannot deduce seconds from a calendar day without specifying `ZoneId` and a reference point.

**A field containing `"P1D"` does not fully state its meaning.** The API contract must specify whether it is processed as a `Period` or a `Duration`.

## 10. Month-Ends and Renewal Rules

Examples:

~~~text
2024-01-31 + P1M = 2024-02-29
2025-01-31 + P1M = 2025-02-28
2024-02-29 + P1Y = 2025-02-28
~~~

This is the valid-date clamping rule when adding a **Period** to `LocalDate`. Because each month has a different length, **adding P1M twice** is not necessarily the same as **adding P2M once**:

~~~text
2024-01-31 + P1M   = 2024-02-29
2024-02-29 + P1M   = 2024-03-29
2024-01-31 + P2M   = 2024-03-31
~~~

If business logic requires **the last day of every month**, manage that rule separately, e.g., with **YearMonth.atEndOfMonth()**. **P1M by itself does not define how recurring subscription cycles are computed**; it is only a calendar amount.

## 11. Java Parsers Support a Specific Subset, Not All of ISO-8601

**Period.parse** reads years/months/weeks/days. **Duration.parse** reads days/hours/minutes/seconds with fixed 24-hour days. Expressions containing **both years, months, days, and hours, minutes, seconds** in general ISO format **cannot be preserved by a single one of the two Java classes**.

Example:

~~~text
P1Y2M3DT4H5M6S
~~~

For requirements needing both a calendar amount and an elapsed duration, an application can use two fields:

~~~json
{
  "calendarPeriod": "P1Y2M3D",
  "timeDuration": "PT4H5M6S"
}
~~~

This is an **illustrative application contract**, not a built-in standard type named `ISOAmount`. You must specify **the order of application**—calendar `Period` first then `Duration`, or vice versa; near DST, order can affect the result.

### 11.1. Period.parse: Accepted vs. Rejected Cases

~~~text
P1Y         Valid: one year
P3M         Valid: three months
P2W         Valid: two weeks, Java converts to P14D
P1Y2M3D     Valid: years, months, days
PT1M        Invalid: minutes, not a Period
P1.5M       Invalid in Java Period.parse
~~~

**Java `Period.parse` has some extensions beyond strict ISO profiles**, including per-component sign syntax and certain combinations involving weeks. Do not rely on Java's parser accepting a string as proof that all other products or ISO parsers accept it.

### 11.2. Duration.parse: Accepted vs. Rejected Cases

~~~text
PT15M       Valid: 15 minutes
PT0.125S    Valid: 0.125 seconds
P2D         Valid: 48 hours
P2DT3H4M    Valid: 51 hours 4 minutes
P1Y         Invalid in Duration.parse
P1M         Invalid: one month
P1W         Invalid in Duration.parse
~~~

`Duration.parse` allows fractional seconds with **at most 9 digits**. There are also signed variants Java accepts that are not part of every strict ISO representation. If a public API requires strict format compliance, add explicit policy checks.

### 11.3. Self-Check with a Java Program

Save as **IsoValidationDemo.java**:

~~~java
import java.time.Duration;
import java.time.Period;
import java.time.format.DateTimeParseException;

public class IsoValidationDemo {
    static void period(String text) {
        try {
            System.out.println("period " + text + "="
                    + Period.parse(text));
        } catch (DateTimeParseException exception) {
            System.out.println("period " + text + "=INVALID");
        }
    }

    static void duration(String text) {
        try {
            System.out.println("duration " + text + "="
                    + Duration.parse(text));
        } catch (DateTimeParseException exception) {
            System.out.println("duration " + text + "=INVALID");
        }
    }

    public static void main(String[] args) {
        period("P1M");
        period("PT1M");
        period("P2W");
        period("P1.5M");

        duration("PT1M");
        duration("P1M");
        duration("P1D");
        duration("P1W");
        duration("P1Y");
    }
}
~~~

~~~bash
javac -encoding UTF-8 IsoValidationDemo.java
java IsoValidationDemo
~~~

**Stdout:**

~~~text
period P1M=P1M
period PT1M=INVALID
period P2W=P14D
period P1.5M=INVALID
duration PT1M=PT1M
duration P1M=INVALID
duration P1D=PT24H
duration P1W=INVALID
duration P1Y=INVALID
~~~

**Note:** `DateTimeParseException` is the common error when a string cannot be parsed. When numeric values exceed type limits or operations overflow, other methods can throw `ArithmeticException` or `DateTimeException` depending on context. Define error policies at the API layer instead of letting bad strings cause unhandled failures.

## 12. Zero, Negative Signs, Precision, and Immutability

### 12.1. Zero Values

~~~java
Period.ZERO.toString();   // "P0D"
Duration.ZERO.toString(); // "PT0S"
~~~

Both equal zero, yet they are two distinct time-amount types. An SLA may require a **non-negative Duration**, while a calendar renewal may stipulate that **Period must not be zero**.

### 12.2. Negative Amounts

**Period** and **Duration** support directed values, including negatives:

~~~java
Duration delta = Duration.between(end, start);
boolean negative = delta.isNegative();
~~~

This is an illustrative snippet with `start`/`end` as previously declared `Instant`s.

**Do not assume every system accepts the same negative-sign syntax**. Some sign forms accepted by Java's parser are extensions. If an API demands strict ISO, allow only the agreed syntax subset.

### 12.3. Sub-Second Precision

~~~java
Duration d = Duration.parse("PT0.125S");

// d.getSeconds() == 0
// d.getNano() == 125_000_000
~~~

When nanoseconds must be preserved, do not convert through **`double`** or epoch-millis and expect exact bit-level restoration. Java class resolution does not imply clock or database precision.

### 12.4. Immutability and Value Comparison

~~~java
Duration original = Duration.parse("PT15M");
Duration next = original.plusSeconds(30);

// original is still PT15M
// next is PT15M30S
~~~

Original objects are not mutated. To check whether two `Duration`/`Period` values are equal, use **equals**, never **==**. For `Period`, remember that `equals` compares fields without auto-normalizing.

## 13. toString and Round-Tripping Do Not Preserve Original Input Text

Conversions:

~~~text
Period.parse("P2W").toString()    → P14D
Duration.parse("P2D").toString()  → PT48H
Duration.parse("PT90S").toString() → PT1M30S
Period.ofMonths(15).toString()   → P15M
Period.ofMonths(15).normalized() → P1Y3M
~~~

The **value** round-trips cleanly:

~~~java
Duration original = Duration.parse("PT90S");
String canonical = original.toString();

boolean sameValue =
        Duration.parse(canonical).equals(original);

// sameValue == true
~~~

Yet **`"PT90S".equals(canonical)`** is `false`.

If the system must **audit literally whether the user entered `P2W` or `P14D`**, store the raw string separately. If caching/deduplicating by value, work on the parsed object or apply a type-appropriate canonicalization rule.

**Do not try to normalize Period into seconds.** `normalized()` only adjusts the years and months fields; it does not interpret days relative to any specific month.

## 14. ISO Dates and Times in java.time

Beyond intervals, Java supports multiple ISO formats for points in time:

| String | Java Type | How to Parse |
|---|---|---|
| **2026-01-02** | LocalDate | LocalDate.parse |
| **09:30:00** | LocalTime | LocalTime.parse |
| **2026-01-02T09:30:00** | LocalDateTime | LocalDateTime.parse |
| **2026-01-02T09:30:00+07:00** | OffsetDateTime | OffsetDateTime.parse |
| **2026-01-02T02:30:00Z** | Instant | Instant.parse |
| **2026-01-02T09:30+07:00[Asia/Ho_Chi_Minh]** | ZonedDateTime | ZonedDateTime.parse |
| **P1M** | Period | Period.parse |
| **PT1M** | Duration | Duration.parse |

**DateTimeFormatter.ISO_LOCAL_DATE**, **ISO_LOCAL_DATE_TIME**, **ISO_OFFSET_DATE_TIME**, **ISO_ZONED_DATE_TIME**, and **ISO_INSTANT** are formatters for dates and times, not replacements for time-amount parsers.

### 14.1. The Letter Z and Offsets

~~~text
2026-01-02T02:30:00Z
2026-01-02T09:30:00+07:00
~~~

The two timestamps above represent **the same Instant**, because 09:30 at offset +07:00 equals 02:30 UTC.

**Z** denotes zero offset in timestamp contexts; it differs from the letter **P** starting a period/duration.

### 14.2. Region Zone in Square Brackets Is a Java ISO-Like Extension

~~~text
2026-01-02T09:30+07:00[Asia/Ho_Chi_Minh]
~~~

Java's **DateTimeFormatter.ISO_ZONED_DATE_TIME** uses a notation appending the region `ZoneId` in square brackets, which is **not pure ISO-8601 syntax**. When exchanging with non-Java systems, receivers may not support this form.

Do not confuse a **regional `ZoneId`** with a fixed offset. A regional `ZoneId` contains offset-transition rules over time, essential for appointments and DST.

### 14.3. YYYY Is Not the Ordinary Calendar Year

When writing custom formatters for ISO dates, distinguish:

- **uuuu**: proleptic year.
- **yyyy**: year-of-era.
- **YYYY**: week-based-year, which can differ in the first/last week of a year.
- **MM**: month; **mm**: minute.

For strict date parsing, use **DateTimeFormatter.ISO_LOCAL_DATE** or an appropriate pattern with **uuuu** and **ResolverStyle.STRICT**. These details pertain to the **date/time** side of ISO, not `Period`/`Duration` parsing.

## 15. Complete Runnable Example: ISO Points and Same Instant

Save as **IsoTimestampDemo.java**:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;

public class IsoTimestampDemo {
    public static void main(String[] args) {
        LocalDate date = LocalDate.parse(
                "2026-01-02",
                DateTimeFormatter.ISO_LOCAL_DATE);

        Instant instant = Instant.parse(
                "2026-01-02T02:30:00Z");

        OffsetDateTime offset = OffsetDateTime.parse(
                "2026-01-02T09:30:00+07:00",
                DateTimeFormatter.ISO_OFFSET_DATE_TIME);

        ZonedDateTime zoned = ZonedDateTime.parse(
                "2026-01-02T09:30+07:00[Asia/Ho_Chi_Minh]",
                DateTimeFormatter.ISO_ZONED_DATE_TIME);

        System.out.println("date=" + date);
        System.out.println("instant=" + instant);
        System.out.println("offsetInstant="
                + offset.toInstant());
        System.out.println("zonedInstant="
                + zoned.toInstant());
        System.out.println("sameInstant="
                + instant.equals(zoned.toInstant()));
    }
}
~~~

~~~bash
javac -encoding UTF-8 IsoTimestampDemo.java
java IsoTimestampDemo
~~~

**Stdout:**

~~~text
date=2026-01-02
instant=2026-01-02T02:30:00Z
offsetInstant=2026-01-02T02:30:00Z
zonedInstant=2026-01-02T02:30:00Z
sameInstant=true
~~~

**Explanation:** Date-only is solely a calendar date; date-time strings with `Z`/offset supply a point on the timeline. Converting time zones changes only display representation, without altering an event's `Instant`.

## 16. ISO Intervals and the Slash (/)

ISO-8601 has interval syntax typically using **/** to separate parts, for example:

~~~text
start/end
start/duration
duration/end

2026-01-01/2026-02-01
2026-01-01/P31D
P31D/2026-02-01
~~~

**An interval is not a Period or Duration**. It also requires start/end points and interpretation rules, especially when endpoints are local dates or date-times.

Standard **`java.time` has no built-in general Interval parser** that handles all variants above and returns a single `Interval` class. When building an API:

1. Choose **LocalDate** if the interval spans calendar dates.
2. Choose **Instant** if the interval spans absolute points in time.
3. Parse and validate boundaries.
4. Specify **whether the start boundary is inclusive and whether the end boundary is inclusive**.
5. Apply **Period/Duration** only when the input includes a time amount and explicit addition rules.

### 16.1. Convention [startInclusive, endExclusive)

A useful convention in systems is:

~~~text
[2026-01-01, 2026-02-01)

Includes 2026-01-01.
Excludes 2026-02-01.
Has 31 calendar days.
~~~

This is an **application business convention**, not a claim that every ISO interval string carries those exact boundary rules. End-exclusive lets adjacent periods chain seamlessly without overlapping boundaries.

### 16.2. Complete Example: Parsing Two Date Boundaries

Save as **IsoIntervalDemo.java**:

~~~java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;

public class IsoIntervalDemo {
    static boolean contains(
            LocalDate day,
            LocalDate startInclusive,
            LocalDate endExclusive) {

        return !day.isBefore(startInclusive)
                && day.isBefore(endExclusive);
    }

    public static void main(String[] args) {
        String text = "2026-01-01/2026-02-01";

        String[] tokens = text.split("/", -1);

        if (tokens.length != 2) {
            throw new IllegalArgumentException("Invalid interval");
        }

        LocalDate start = LocalDate.parse(tokens[0]);
        LocalDate end = LocalDate.parse(tokens[1]);

        if (!start.isBefore(end)) {
            throw new IllegalArgumentException("Invalid range");
        }

        System.out.println("start=" + start);
        System.out.println("endExclusive=" + end);
        System.out.println("days="
                + ChronoUnit.DAYS.between(start, end));

        System.out.println("jan31="
                + contains(LocalDate.of(2026, 1, 31), start, end));

        System.out.println("atEnd="
                + contains(end, start, end));
    }
}
~~~

~~~bash
javac -encoding UTF-8 IsoIntervalDemo.java
java IsoIntervalDemo
~~~

**Stdout:**

~~~text
start=2026-01-01
endExclusive=2026-02-01
days=31
jan31=true
atEnd=false
~~~

The example only decodes the **start/end form of two `LocalDate`s**. It does not support **start/duration**, **duration/end**, or repeating intervals. For a specific API requirement, clear syntax restriction is an advantage for validation.

### 16.3. Repeating Intervals and the Symbol R

ISO-8601 also defines repeating interval representations in applicable profiles, typically using the symbol **R**. That does not turn **Period.parse** or **Duration.parse** into a scheduler.

A recurring schedule also requires iteration count, local time, `ZoneId`, DST rules (gap/overlap), end date, retry mechanisms, and duplicate-run prevention. Never pass **`R...`** strings into `Period`/`Duration` parsers expecting a complete schedule.

## 17. Business Scenarios

### 17.1. Timeout After 15 Minutes

~~~java
Instant createdAt =
        Instant.parse("2026-01-01T10:00:00Z");

Duration ttl = Duration.parse("PT15M");
Instant expiresAt = createdAt.plus(ttl);

// expiresAt == 2026-01-01T10:15:00Z
~~~

This is an illustrative snippet. **15-minute TTL** means a fixed length, suited for `Duration`. No `ZoneId` is needed when adding to an `Instant`.

### 17.2. Renewing One Calendar Month

~~~java
LocalDate due = LocalDate.of(2024, 1, 31);
LocalDate next = due.plus(Period.parse("P1M"));

// next == 2024-02-29
~~~

If business rules require expiration at "start of the next day Hanoi time", you need a **`ZoneId`** and day-boundary rules. `Period` by itself does not determine what time of day the new term begins.

### 17.3. Exact 24 Hours or Tomorrow?

| Need | Recommended |
|---|---|
| "Exactly 24 hours after this instant" | **Duration.ofHours(24)** |
| "Same wall-clock time tomorrow in New York" | **ZonedDateTime.plusDays(1)** |
| "Start of tomorrow in the customer's region" | **LocalDate.plusDays(1).atStartOfDay(zone)** |
| "One calendar month later" | **Period.ofMonths(1)** and calendar anchor |
| "Run every working day" | Custom business-day calendar rules, not `Duration` alone |

**Do not treat ISO-8601 durations as a complete definition of all recurring schedules.**

## 18. Common Mistakes

### Mistake 1 — Confusing One Month with One Minute

~~~text
P1M  = 1 month
PT1M = 1 minute
~~~

The `T` marker determines the meaning of `M`. Do not guess the unit solely from the trailing letter of the string.

### Mistake 2 — Using Duration to Parse Calendar Years/Months

~~~java
Duration.parse("P1M"); // DateTimeParseException
~~~

Use **Period.parse("P1M")**.

### Mistake 3 — Using Period to Parse Minutes

~~~java
Period.parse("PT1M"); // DateTimeParseException
~~~

Use **Duration.parse("PT1M")**.

### Mistake 4 — Treating Every P1D as One Local Day

**Duration.parse("P1D")** is 24 fixed hours, while **Period.parse("P1D")** is one calendar day when added to an appropriate temporal type. Across DST, the two results can differ.

### Mistake 5 — Arbitrarily Converting Months into 30 Days

Months vary in length. For calendar periods, you need a start point—and sometimes a `ZoneId`—to determine exact elapsed time.

### Mistake 6 — Relying on toString to Preserve Exact User Input

Period `P2W` becomes `P14D`; Duration `P2D` becomes `PT48H`. If you must audit the original input, store the raw string separately.

### Mistake 7 — Assuming Period.normalized() Converts Days into Months

The method only normalizes years/months fields. It cannot convert day counts into general month counts.

### Mistake 8 — Treating P1Y2M3DT4H as a Complete Period

`Period` does not store H/M/S; `Duration` does not store Y/months. Combining both requires a composite data type or a two-part contract.

### Mistake 9 — Using DateTimeFormatter.ISO_INSTANT to Parse Duration

`ISO_INSTANT` is for **timestamps**; time amounts use **Duration.parse** or **Period.parse**.

### Mistake 10 — Passing Offset-less LocalDateTime as an Absolute Timestamp

~~~text
2026-01-02T09:30
~~~

Insufficient to identify an `Instant`; requires offset/zone. If the system defaults to UTC, that must be explicitly stated in the contract.

### Mistake 11 — Assuming [Europe/Paris] Is Pure ISO Accepted by Every Parser

That is Java's ISO-like extension; verify receiver compatibility via integration tests.

### Mistake 12 — Using Raw String Equality to Determine Equal Values

**PT90S** and **PT1M30S** represent the same `Duration` amount. Parse and compare values.

### Mistake 13 — Ignoring Zero, Negative Signs, and Overflow

A negative or zero `Duration` can parse cleanly yet violate business SLA/TTL rules. Validate acceptable amounts and numeric bounds.

### Mistake 14 — Replacing Standard Parsers with Simple Regexes

Hand-rolled regexes easily miss field ordering, precision, signs, and value limits. Use Java's parser, then validate any strict-ISO policy the application requires.

### Mistake 15 — Using an Interval String and Implicitly Assuming endInclusive

Specify `[start, end)`, `[start, end]`, or another rule explicitly; never guess from the `/` separator.

### Mistake 16 — Writing Unitless Epoch Numbers

Epoch seconds/milliseconds are numeric timestamps, not `Period`/`Duration` strings. If an API uses numbers, the schema must explicitly state the unit.

### Mistake 17 — Assuming One Successful Parse Means Strict ISO Everywhere

Java's parsers include extensions beyond strict ISO. Cross-system APIs must agree on the supported syntax subset and version.

### Mistake 18 — Using Duration to Represent Monthly Recurring Schedules

Calendar-month cycles require `Period`, calendar anchor, and `ZoneId` when generating schedules in a location.

## 19. Pre-Production Testing Checklist

| Test Case | Value or Result to Verify |
|---|---|
| Basic Period | `P1Y2M3D` → `years=1, months=2, days=3` |
| Weeks | `Period.parse("P2W")` → `P14D` |
| Month vs. minute | `P1M` differs from `PT1M` |
| Duration seconds | `PT90S` → `PT1M30S` |
| Duration days | `P2D` → `PT48H` |
| Fractional seconds | `PT0.125S` → `125,000,000` nanos |
| Parse failures | `Period.parse("PT1M")`; `Duration.parse("P1M")` |
| Normalization | `P15M.normalized()` → `P1Y3M` |
| Zero | `Period.ZERO = P0D`, `Duration.ZERO = PT0S` |
| End-of-month | `2024-01-31 + P1M` → `2024-02-29` |
| DST | `Period P1D = 23h` vs. `Duration P1D = 24h` in the example |
| ISO date/time | Offset `+07` matches `Z` as an `Instant` |
| Date-only interval | `[2026-01-01, 2026-02-01)` has 31 days |
| Round-trip | `parse → toString → parse` preserves **value**, not necessarily raw text |
| Cross-system compatibility | Are weeks/signs/region zones accepted by the receiver? |
| Security/validation | Oversized input, huge numbers, zero/negative, non-contract format |

### 19.1. What Should an API Contract Answer?

1. Is this a **calendarPeriod** or an **elapsedDuration**?
2. Which ISO forms are supported: Y/M/W/D or only H/M/S?
3. Are negative numbers and zero allowed?
4. Is precision supported down to nanoseconds or only milliseconds?
5. Must the raw string be retained for auditing or digital signatures?
6. If computing an `Instant` from a `Period`, which start point and `ZoneId` are used?
7. If the data is an interval, what inclusivity rules apply to start/end?
8. Java's parser may accept extensions, so will a strict-ISO partner accept them too?
9. Is overflow protection required?
10. Under DST and month-ends, what is the business calculation rule?

## 20. Self-Check Exercises

**Q1.** In ISO amount syntax, what does the letter `P` stand for?

**Q2.** What role does `T` play in `PT1H30M`?

**Q3.** What are `P1M` and `PT1M` respectively?

**Q4.** What does Java `Period.parse("P2W").toString()` produce?

**Q5.** What does Java `Duration.parse("P2D").toString()` produce?

**Q6.** Can `P1M` be converted into a fixed number of seconds valid for every month?

**Q7.** What does `Period.ofMonths(15).normalized()` return?

**Q8.** What is `Duration.parse("PT0.125S").getNano()`?

**Q9.** Does `Duration.parse("P1M")` succeed?

**Q10.** Does `Period.parse("PT1M")` succeed?

**Q11.** What does `Duration.parse("PT90S").toString()` return?

**Q12.** On New York's March 2024 DST transition day, how does adding a `Period` `P1D` differ from a `Duration` `P1D`?

**Q13.** Does `"2026-01-02T09:30:00"` contain enough information to identify an `Instant`?

**Q14.** Does `"2026-01-02T09:30:00+07:00"` identify an `Instant`?

**Q15.** Is the region string `[Asia/Ho_Chi_Minh]` pure ISO-8601?

**Q16.** Does Java have a built-in `Interval` parser reading all `start/end`, `start/duration`, and repeating interval variants?

**Q17.** In `[2026-01-01, 2026-02-01)`, is Feb 1 included, and how many days are there?

**Q18.** Why can `P12M` and `P1Y` be unequal under `Period.equals` despite having the same total months?

**Q19.** Should a 15-minute timeout be `PT15M` or `P15M`?

**Q20.** Can you blindly forward every string accepted by Java `Period.parse` to a partner requiring strict ISO?

### Answers

1. **Starts the time-amount representation**.
2. **Separates the hours/minutes/seconds part**; `M` after `T` is minutes.
3. **One calendar month** and **one minute**.
4. **P14D**.
5. **PT48H**.
6. **No**, months vary in length on the calendar.
7. **P1Y3M**.
8. **125,000,000 nanoseconds**.
9. **No**, because `M` before `T` is months and `Duration` does not store months.
10. **No**, because `Period` does not store minutes.
11. **PT1M30S**.
12. **Period** follows calendar-day addition and may span 23 hours; **Duration** adds a fixed 24 hours, so local time may shift.
13. **No**, it lacks an offset or `ZoneId`.
14. **Yes**, the offset fixes a point on the timeline.
15. **No**; appending a region zone in square brackets is a Java ISO-like extension.
16. **No**, not in the standard `java.time` library.
17. **No**; there are **31 days**.
18. **`equals` compares raw fields** without calling `normalized`.
19. **PT15M**, because it is 15 minutes, not 15 months.
20. **No**; you must verify the syntax subset both parties actually support.

## 21. Summary

**ISO-8601** provides a structured representation for dates, times, time amounts, and intervals. Specifically for **time intervals in Java**:

- **Period** represents **calendar years/months/days**.
- **Duration** represents **seconds/nanos**, treating days as 24 hours.
- **P1M = one month; PT1M = one minute**.
- **P1D as a Period** differs from **P1D as a Duration** when applied to a `ZonedDateTime` across DST.
- **toString()** can canonicalize notation: **P2W → P14D**, **P2D → PT48H**, **PT90S → PT1M30S**.
- Java parsers support **subsets and specific extensions** of general ISO-8601 notation; do not treat them as proof that strict-ISO partners accept every string.
- **Date/time strings**, **temporal amount strings**, and **intervals** are distinct semantic objects.
- When integrating, document data types, units, precision, zones, DST, negative/zero policies, and boundary rules.

### Official Documentation Still Applicable in Modern Java

- [Period — Java SE 26: parse, normalized, calendar-based amount](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Period.html)
- [Duration — Java SE 26: parse, seconds/nanos, toString, and fixed days](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html)
- [DateTimeFormatter — Java SE 26: ISO_LOCAL_DATE, ISO_OFFSET_DATE_TIME, ISO_INSTANT, ISO_ZONED_DATE_TIME](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [LocalDate — Java SE 26: Period addition and month-ends](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html)
- [Instant — Java SE 26: timestamps and timeline](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html)
- [ZonedDateTime — Java SE 26: calendar vs. Duration addition and DST](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html)
- [DateTimeParseException — Java SE 26: parse failure](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeParseException.html)

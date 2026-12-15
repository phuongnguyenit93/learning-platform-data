# Period and Year/Month/Day Intervals in Java 8+

## 1. Why Is Period Needed?

When we say "a contract has a term of **1 year, 2 months, and 3 days**", "the customer gets renewed after **one calendar month**", or "how many **years, months, and days** old is this person", we are talking about **calendar-based intervals**, not a fixed number of seconds.

**java.time.Period** (available since Java 8 and still supported) represents an amount of time in the ISO-8601 calendar system using three parts: **years**, **months**, and **days**.

~~~java
Period term = Period.of(1, 2, 3);
// P1Y2M3D
~~~

Period **does not store a start date**, hours, minutes, seconds, offset, or ZoneId. The actual amount of elapsed time a Period corresponds to can depend on **the date to which it is applied**. One month starting from Jan 31 does not have the same length as one month starting from Apr 1.

| Problem | Choose Type |
| --- | --- |
| Contract term in years/months/days | **Period** |
| Difference between two civil dates | **Period.between(LocalDate, LocalDate)** |
| One calendar month after a start date | **LocalDate.plusMonths** or **plus(Period.ofMonths(1))** |
| Exact duration of 36 hours, 90 minutes | **Duration** |
| Total days between two LocalDates | **ChronoUnit.DAYS.between** |
| An absolute point in time | **Instant** |
| Date-time in a region with DST | **ZonedDateTime** and ZoneId |

Lesson goal: understand Period, factories/parsing, computing differences, reading fields, normalization, comparison, addition/subtraction, negative values, end-of-month, DST, age calculation, renewal schedules, and code testing. All standalone runnable examples have been compiled and verified against actual stdout.

## 2. Period vs. Duration

**Period** expresses a calendar-based amount: years, months, and days. **Duration** expresses a clock-based amount: seconds and nanoseconds.

~~~java
Period oneMonth = Period.ofMonths(1);
Period oneCalendarDay = Period.ofDays(1);

Duration exactDay = Duration.ofDays(1);
Duration ninetyMinutes = Duration.ofMinutes(90);
~~~

**Period.ofMonths(1)** does not equal 30 days in every situation. **Period.ofDays(1)** applied to a ZonedDateTime across DST can result in an Instant only 23 or 25 hours away from the original point; **Duration.ofDays(1)** is always 24 elapsed hours.

**Period has no ofHours or ofMinutes methods.** If a user asks to "wait 90 minutes" or "complete within 36 hours", use Duration. If the requirement is "the 31st of next month" or "renew for one year", use calendar operations together with business rules.

**An amount of time and a point in time are different:** Period is only an amount; to get a due date, you need a start `LocalDate`. To get an exact `Instant` at the end of a term, you also need a time of day and a zone.

## 3. Creating Period with Factories

~~~java
Period twoYears = Period.ofYears(2);     // P2Y
Period fifteenMonths = Period.ofMonths(15); // P15M
Period twoWeeks = Period.ofWeeks(2);     // P14D
Period tenDays = Period.ofDays(10);      // P10D
Period combined = Period.of(1, 2, 3);   // P1Y2M3D
Period zero = Period.ZERO;              // P0D
~~~

**Period.ofWeeks(2)** converts weeks into **14 days** and does not store a separate weeks component. The three fields of Period are always **years, months, days** (each of which can be 0 or negative).

**Period.ofMonths(15)** keeps **15 months**; it does not automatically normalize into one year and three months. Calling **normalized()** performs that normalization when needed.

~~~java
Period backward = Period.of(0, -2, 5);
// P-2M5D
~~~

Period is a directed amount and does not prohibit negative components on its own. For contracts that must have positive terms, the application itself needs to enforce bounds and validate data.

## 4. P1Y2M3D Strings and Parsing

**Period.parse** accepts strings in the API's Period format:

~~~java
Period p = Period.parse("P1Y2M3D");

System.out.println(p.getYears());  // 1
System.out.println(p.getMonths()); // 2
System.out.println(p.getDays());   // 3
~~~

The letter **P** marks the period section, **Y** is years, **M** is months, and **D** is days.

| Input | toString | Meaning |
| --- | --- | --- |
| P2Y | P2Y | Two years |
| P3M | P3M | Three months |
| P5D | P5D | Five days |
| P2W | P14D | Two weeks converted to 14 days |
| P1Y2M3D | P1Y2M3D | Years/months/days |
| P-1Y2M | P-1Y2M | Negative years, positive months |
| -P1Y2M | P-1Y-2M | Leading minus sign applies to both fields |

**P1M is one month. PT1M is one minute**, which belongs to Duration syntax, not Period.

~~~java
Period month = Period.parse("P1M");
Duration minute = Duration.parse("PT1M");
~~~

Period.parse is not meant to read free-form natural language strings or `dd/MM/yyyy` date formats. When parsing input from an API, validate the format, numeric bounds, rules allowing negative/zero values, and handle **DateTimeParseException**.

## 5. getYears, getMonths, and getDays Are Not Total Length

~~~java
Period p = Period.of(1, 2, 10);

int years = p.getYears();   // 1
int months = p.getMonths(); // 2
int days = p.getDays();     // 10
~~~

**getDays() = 10** is the **days** field, not the total number of days in one year, two months, and ten days. **getMonths() = 2** is not the total month portion of one year and two months.

~~~java
long totalMonths = Period.of(1, 2, 10).toTotalMonths();
// 14; ignores the 10 days.
~~~

**toTotalMonths() = years*12 + months** returns a `long` and does not convert `days`. If you need the exact total days from a Period that has months/years, choose an anchor start date and calculate:

~~~java
LocalDate start = LocalDate.of(2025, 1, 31);
LocalDate end = start.plus(Period.ofMonths(1));

long days = ChronoUnit.DAYS.between(start, end);
// 28
~~~

This snippet requires `import java.time.*` and `java.time.temporal.ChronoUnit`.

Do not use the formula `years*365 + months*30 + days` for contract dates unless an explicit approximation convention has been defined. Month lengths vary, and years can be leap years.

## 6. Period.between Two LocalDates

~~~java
LocalDate start = LocalDate.of(2010, 1, 15);
LocalDate end = LocalDate.of(2011, 3, 18);

Period between = Period.between(start, end);
System.out.println(between); // P1Y2M3D
~~~

Meaning: from 2010-01-15 to 2011-01-15 is one year; to 2011-03-15 adds two months; to 2011-03-18 adds three days.

The API takes **startDateInclusive** and **endDateExclusive**. It calculates complete months and then the remaining days, then splits total months into years/months at 12 months/year. This is a **calendar-based** difference, not a seconds interval.

If `end` is before `start`, the result can be negative:

~~~java
Period backward = Period.between(
        LocalDate.of(2025, 5, 1),
        LocalDate.of(2025, 4, 20));

System.out.println(backward); // P-11D
~~~

A negative value is not necessarily an error. However, if business rules require non-negative terms, you must validate start/end dates before calculating.

**End-exclusive boundary** describes two-point interval arithmetic. If a contract counts the end date itself in the number of days used, that is a separate **inclusive** day-counting policy; do not automatically add 1 day to every `Period.between` result.

## 7. Period.between vs. ChronoUnit.between

| API | Result | Meaning |
| --- | --- | --- |
| Period.between(a,b) | **Period** | Interval in Y/M/D |
| a.until(b) | **Period** | LocalDate interval calculation |
| ChronoUnit.DAYS.between(a,b) | **long** | Number of days between two LocalDates |
| ChronoUnit.MONTHS.between(a,b) | **long** | Number of complete months |
| ChronoUnit.YEARS.between(a,b) | **long** | Number of complete years |

An interesting edge case:

~~~java
LocalDate a = LocalDate.of(2024, 1, 31);
LocalDate b = LocalDate.of(2024, 2, 29);

System.out.println(Period.between(a, b));
// P29D

System.out.println(ChronoUnit.MONTHS.between(a, b));
// 0

System.out.println(ChronoUnit.DAYS.between(a, b));
// 29
~~~

Even though **a.plusMonths(1)** produces **2024-02-29** under end-of-month clamping rules, **ChronoUnit.MONTHS.between(a,b)** returns 0 because the complete-month algorithm compares day-of-month.

**Do not assume adding 1 month and measuring elapsed months are exact inverses across all dates.** Renewal schedules and warranty terms need explicit end-of-month rules.

## 8. Immutable, Value-Based Period and Operations

Period is **immutable** and **thread-safe**. Arithmetic operations return a Period value instead of mutating the original instance.

~~~java
Period original = Period.of(1, 2, 3);

Period plus = original.plusMonths(2);     // P1Y4M3D
Period minus = original.minusDays(1);     // P1Y2M2D
Period doubleTerm = original.multipliedBy(2); // P2Y4M6D
Period negated = original.negated();      // P-1Y-2M-3D

System.out.println(original); // P1Y2M3D
~~~

You can use **plusYears/plusMonths/plusDays**, **minusYears/minusMonths/minusDays**, **plus(TemporalAmount)**, **minus(TemporalAmount)**, **withYears/withMonths/withDays**, **multipliedBy**, and **negated**.

Distinguish **withMonths** and **plusMonths**:

~~~java
Period p = Period.of(1, 2, 3);
Period replaced = p.withMonths(5); // P1Y5M3D
Period increased = p.plusMonths(5); // P1Y7M3D
~~~

**withMonths(5)** sets the months field to 5, whereas **plusMonths(5)** adds 5 months to the existing field.

Because Period is a **value-based class**, do not use **==** to compare values, do not rely on caching/`identityHashCode`, and do not use a Period instance itself as a **synchronized** monitor. Use **equals** when comparing by value.

If an operation overflows the `int` range of fields, it can throw **ArithmeticException**; when adding a Period to a LocalDate exceeds the valid date range, it can throw **DateTimeException**.

## 9. normalized Only Adjusts years/months

~~~java
Period raw = Period.ofMonths(15);
Period norm = raw.normalized();

System.out.println(raw);  // P15M
System.out.println(norm); // P1Y3M
~~~

**normalized()** carries months into years so that months have an absolute value less than 12, leaving days untouched. It does not convert days into months:

~~~java
Period fortyDays = Period.ofDays(40);

System.out.println(fortyDays.normalized());
// P40D
~~~

Because months have no fixed length, without a start date you cannot say 40 days equals "one month and ten days" on a calendar.

A mixed-sign case:

~~~java
Period mixed = Period.of(1, -2, 3);

System.out.println(mixed);              // P1Y-2M3D
System.out.println(mixed.normalized()); // P10M3D
~~~

The one-year-minus-two-months part becomes ten months; three days remains unchanged. **normalized does not convert a Period into a number of seconds or actual days**.

## 10. equals, isZero, isNegative

~~~java
Period oneYear = Period.ofYears(1);
Period twelveMonths = Period.ofMonths(12);

System.out.println(oneYear.equals(twelveMonths)); // false
~~~

**Period.equals** compares **all three fields—years, months, days—**without calling normalized. Therefore **P1Y** and **P12M** differ when compared directly, even though:

~~~java
boolean sameAfterNormalization =
        oneYear.normalized().equals(twelveMonths.normalized());
// true
~~~

If you want to deduplicate by total years/months, choose an intentional normalization policy. For Periods containing days, you cannot automatically convert days into whole months without a reference date.

~~~java
System.out.println(Period.ZERO.isZero()); // true

Period mixed = Period.of(1, -2, 3);
System.out.println(mixed.isNegative()); // true
~~~

**isNegative()** is true **if any of the fields is negative**; it is not a check for whether "the overall actual length is negative". A Period can carry different signs across its fields.

Period has no natural ordering by absolute length applicable to all dates: **P1M** can be longer or shorter than **P30D** depending on the start date. Do not use lexicographic `toString` comparison or assume `months*30` for exact ordering.

## 11. Applying Period to LocalDate

~~~java
LocalDate start = LocalDate.of(2010, 1, 15);
Period term = Period.of(1, 2, 3);

LocalDate due = start.plus(term);
System.out.println(due); // 2011-03-18
~~~

**LocalDate.plus(Period)** adds the calendar amount. **LocalDate.minus(Period)** subtracts the amount. Period also has `addTo`/`subtractFrom` per the `TemporalAmount` interface, though **date.plus(period)** is usually more readable.

**A Period has no fixed due date without a start date.** Applying P1M to Jan 31 differs in elapsed days from applying it to Apr 1.

### End of Month

~~~java
LocalDate jan31 = LocalDate.of(2025, 1, 31);

System.out.println(jan31.plus(Period.ofMonths(1)));
// 2025-02-28

System.out.println(jan31.plus(Period.ofDays(30)));
// 2025-03-02
~~~

When the day-of-month does not exist in the target month, LocalDate clamps to the last valid day of the target month.

~~~java
LocalDate leap = LocalDate.of(2024, 2, 29);

System.out.println(leap.plus(Period.ofYears(1)));
// 2025-02-28
~~~

This is the API behavior; it does not automatically replace an application's contract expiration, birthday, or billing cycle policy.

### Adding Combined Years/Months Differs from Step-by-Step Addition

~~~java
LocalDate leapStart = LocalDate.of(2020, 2, 29);

LocalDate grouped = leapStart.plus(Period.of(1, 1, 0));
LocalDate chained = leapStart.plusYears(1).plusMonths(1);

System.out.println(grouped); // 2021-03-29
System.out.println(chained); // 2021-03-28
~~~

A Period with years and months applies **total months** before adding days; whereas chaining `plusYears` first clamps Feb 29 to 2021-02-28, and then `plusMonths` lands on Mar 28.

**Do not treat these two expressions as intuitively equivalent** if business logic involves end-of-month/leap-year boundaries. Tests should include Feb 29 and days 28, 29, 30, 31.

## 12. Monthly Renewals: Anchored vs. Chained

A contract starts on **2025-01-31** and renews every month.

**Anchored:** each term is calculated from the original signup date, meaning term n = `anchor.plusMonths(n)`.

**Chained:** each term takes the previous term's date and adds one month.

Results:

| Term | From Original Anchor Date | Chained from Previous Term |
| --- | --- | --- |
| 1 | 2025-02-28 | 2025-02-28 |
| 2 | 2025-03-31 | 2025-03-28 |
| 3 | 2025-04-30 | 2025-04-28 |

Anchored code:

~~~java
LocalDate anchor = LocalDate.of(2025, 1, 31);

LocalDate first = anchor.plusMonths(1);  // 2025-02-28
LocalDate second = anchor.plusMonths(2); // 2025-03-31
LocalDate third = anchor.plusMonths(3);  // 2025-04-30
~~~

Chained code uses a `date` variable updated after each `date.plus(Period.ofMonths(1))`.

Neither approach is universally "right" for all contracts. If the requirement is **end of every month**, model it directly:

~~~java
LocalDate due =
        YearMonth.from(anchor).plusMonths(2).atEndOfMonth();
// 2025-03-31
~~~

For a signup date on the 15th, do not assume the due date is end-of-month. Specify the **anchor, adjustment rule, and nonexistent-day policy** directly in the contract/API.

## 13. Age Calculation and People Born on Feb 29

~~~java
LocalDate birth = LocalDate.of(2000, 2, 29);
LocalDate asOf = LocalDate.of(2025, 3, 1);

int yearsCompleted = Period.between(birth, asOf).getYears();
// 25
~~~

**Period.between(...).getYears()** returns the years component under the API's calendar calculation, which is useful for many applications. However, legal age or birthday programs may require **specific rules for a Feb 29 birthday in non-leap years**.

Verified example:

~~~java
LocalDate birth = LocalDate.of(2000, 2, 29);

System.out.println(
        Period.between(birth, LocalDate.of(2025, 2, 28)).getYears());
// 24

System.out.println(
        Period.between(birth, LocalDate.of(2025, 3, 1)).getYears());
// 25
~~~

Do not claim the API decides legal regulations for you. Store the exact birth `LocalDate`, select the reference date in a valid time zone, define the Feb 29 policy, and test Feb 28–Mar 1.

**In unit tests**, use fixed reference dates or `Clock.fixed` instead of calling `LocalDate.now()` directly; avoid discrepancies across test machine dates and time zones.

## 14. Period Across DST Is Not 24 Elapsed Hours

**Period.ofDays(1)** adds one **calendar** day, trying to preserve the local wall-clock time of `ZonedDateTime`. **Duration.ofDays(1)** is an exact **24 real hours**.

~~~java
ZonedDateTime start = ZonedDateTime.of(
        2025, 3, 29, 12, 0, 0, 0,
        ZoneId.of("Europe/Paris"));

ZonedDateTime calendarNext =
        start.plus(Period.ofDays(1));
ZonedDateTime elapsedNext =
        start.plus(Duration.ofDays(1));
~~~

When Paris switches to summer time on 2025-03-30, the verified output is:

~~~text
calendar next: 2025-03-30T12:00+02:00[Europe/Paris]
elapsed next: 2025-03-30T13:00+02:00[Europe/Paris]
elapsed hours calendar: 23
~~~

The span **from 12:00 the previous day to 12:00 the next day** has only 23 real hours because the clocks spring forward one hour. A one-day Duration always adds 24 hours, landing on 13:00.

**Application:** daily local schedules should use calendar days; 24-hour wait times should use Duration; actual hours worked should use check-in/out Instants, Duration, and timekeeping policies. **Period cannot be applied directly as "one month" to an Instant** without calendar/ZoneId semantics.

## 15. Standalone Java Program: Verifying Period Operations

Create file **PeriodCalendarDemo.java**:

~~~java
import java.time.*;
import java.time.temporal.ChronoUnit;

public class PeriodCalendarDemo {
    public static void main(String[] args) {
        Period custom = Period.of(1, 2, 3);
        Period parsed = Period.parse("P1Y2M3D");
        System.out.println("created: " + custom);
        System.out.println("parsed equal: " + custom.equals(parsed));
        System.out.println("weeks: " + Period.ofWeeks(2));
        System.out.println("parsed weeks: " + Period.parse("P2W"));

        LocalDate start = LocalDate.of(2010, 1, 15);
        LocalDate end = LocalDate.of(2011, 3, 18);
        Period between = Period.between(start, end);
        System.out.println("between: " + between);
        System.out.println("start plus between: " + start.plus(between));
        System.out.println("fields: " + between.getYears()
                + "y " + between.getMonths() + "m " + between.getDays() + "d");

        Period raw = Period.ofMonths(15);
        Period normalized = raw.normalized();
        System.out.println("raw and normalized: " + raw + " / " + normalized);
        System.out.println("raw equals normalized: " + raw.equals(normalized));
        System.out.println("year equals twelve months: "
                + Period.ofYears(1).equals(Period.ofMonths(12)));
        System.out.println("total months: " + raw.toTotalMonths());
        System.out.println("days excluded from months: "
                + Period.of(1, 2, 10).toTotalMonths());

        Period mixed = Period.of(1, -2, 3);
        System.out.println("mixed negative: " + mixed.isNegative());
        System.out.println("mixed normalized: " + mixed.normalized());
        System.out.println("zero: " + Period.ZERO + " / " + Period.ZERO.isZero());
        System.out.println("backward: "
                + Period.between(LocalDate.of(2025, 5, 1),
                                 LocalDate.of(2025, 4, 20)));
        System.out.println("signed parse: " + Period.parse("P-1Y2M")
                + " / " + Period.parse("-P1Y2M"));

        LocalDate lastJan = LocalDate.of(2025, 1, 31);
        System.out.println("jan31 plus month: "
                + lastJan.plus(Period.ofMonths(1)));
        System.out.println("jan31 plus 30d: "
                + lastJan.plus(Period.ofDays(30)));

        LocalDate leap = LocalDate.of(2024, 2, 29);
        System.out.println("leap plus year: "
                + leap.plus(Period.ofYears(1)));

        LocalDate leapStart = LocalDate.of(2020, 2, 29);
        System.out.println("grouped year+month: "
                + leapStart.plus(Period.of(1, 1, 0)));
        System.out.println("separate year then month: "
                + leapStart.plusYears(1).plusMonths(1));

        LocalDate jan31Leap = LocalDate.of(2024, 1, 31);
        LocalDate feb29Leap = LocalDate.of(2024, 2, 29);
        System.out.println("jan31 to feb29 period: "
                + Period.between(jan31Leap, feb29Leap));
        System.out.println("complete months: "
                + ChronoUnit.MONTHS.between(jan31Leap, feb29Leap));
        System.out.println("days between: "
                + ChronoUnit.DAYS.between(jan31Leap, feb29Leap));

        LocalDate birth = LocalDate.of(2000, 2, 29);
        LocalDate feb28 = LocalDate.of(2025, 2, 28);
        LocalDate march1 = LocalDate.of(2025, 3, 1);
        System.out.println("age Feb28: "
                + Period.between(birth, feb28).getYears());
        System.out.println("age Mar01: "
                + Period.between(birth, march1).getYears());

        ZonedDateTime paris = ZonedDateTime.of(
                2025, 3, 29, 12, 0, 0, 0,
                ZoneId.of("Europe/Paris"));
        ZonedDateTime calendarNext = paris.plus(Period.ofDays(1));
        ZonedDateTime elapsedNext = paris.plus(Duration.ofDays(1));
        System.out.println("calendar next: " + calendarNext);
        System.out.println("elapsed next: " + elapsedNext);
        System.out.println("elapsed hours calendar: "
                + Duration.between(paris, calendarNext).toHours());

        System.out.println("period with days: "
                + Period.of(1, 2, 10));
        System.out.println("double period: "
                + Period.of(1, 2, 3).multipliedBy(2));
        System.out.println("negated: "
                + Period.of(1, 2, 3).negated());
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac PeriodCalendarDemo.java
java PeriodCalendarDemo
~~~

**Exact compiled and executed stdout:**

~~~text
created: P1Y2M3D
parsed equal: true
weeks: P14D
parsed weeks: P14D
between: P1Y2M3D
start plus between: 2011-03-18
fields: 1y 2m 3d
raw and normalized: P15M / P1Y3M
raw equals normalized: false
year equals twelve months: false
total months: 15
days excluded from months: 14
mixed negative: true
mixed normalized: P10M3D
zero: P0D / true
backward: P-11D
signed parse: P-1Y2M / P-1Y-2M
jan31 plus month: 2025-02-28
jan31 plus 30d: 2025-03-02
leap plus year: 2025-02-28
grouped year+month: 2021-03-29
separate year then month: 2021-03-28
jan31 to feb29 period: P29D
complete months: 0
days between: 29
age Feb28: 24
age Mar01: 25
calendar next: 2025-03-30T12:00+02:00[Europe/Paris]
elapsed next: 2025-03-30T13:00+02:00[Europe/Paris]
elapsed hours calendar: 23
period with days: P1Y2M10D
double period: P2Y4M6D
negated: P-1Y-2M-3D
~~~

**This example uses exclusively APIs available since Java 8** (executed with a Java 17 compatible compiler). All input dates are fixed; the DST lines use Europe/Paris rules for 2025 in the JDK's timezone data. For future schedules, an appropriately updated tzdb should be used.

## 16. Standalone Java 8 Program: Renewal Cycles and Age

Create file **PeriodRenewalDemo.java**:

~~~java
import java.time.*;

public class PeriodRenewalDemo {
    public static void main(String[] args) {
        LocalDate anchor = LocalDate.of(2025, 1, 31);
        LocalDate chained = anchor;

        for (int month = 1; month <= 3; month++) {
            chained = chained.plus(Period.ofMonths(1));
            LocalDate anchored = anchor.plusMonths(month);
            System.out.println("month " + month + ": anchored=" + anchored
                    + ", chained=" + chained);
        }

        LocalDate birth = LocalDate.of(2000, 2, 29);
        for (LocalDate asOf : new LocalDate[] {
                LocalDate.of(2025, 2, 28),
                LocalDate.of(2025, 3, 1)}) {
            int completedYears = Period.between(birth, asOf).getYears();
            System.out.println("age on " + asOf + ": " + completedYears);
        }
    }
}
~~~

Run with JDK 8+:

~~~bash
javac PeriodRenewalDemo.java
java PeriodRenewalDemo
~~~

**Stdout verified with `javac --release 8`:**

~~~text
month 1: anchored=2025-02-28, chained=2025-02-28
month 2: anchored=2025-03-31, chained=2025-03-28
month 3: anchored=2025-04-30, chained=2025-04-28
age on 2025-02-28: 24
age on 2025-03-01: 25
~~~

The key takeaway here is not that the two schedules have different numbers of renewals, but **how the base date is chosen for each addition**. The anchored schedule keeps March on the 31st if it exists, while the chained schedule follows Feb 28 onto the 28th.

## 17. Common Pitfalls

- **Assuming a month is 30 days or a year is 365 days:** not true for all dates.
- **Using `getDays` as total days:** `getDays` is only one field.
- **Expecting `normalized` to convert `P40D` into months:** only years/months are normalized.
- **Expecting `P1Y.equals(P12M)` to be true:** `equals` checks raw fields without normalizing.
- **Assuming `isNegative` indicates a negative scalar length:** having any single negative component makes it true.
- **Using `PT1M` as a one-month Period:** `PT1M` is one minute in Duration.
- **Adding years/months in multiple steps and assuming it equals a single Period:** they differ on intermediate date clamping, especially Feb 29.
- **Computing chained renewals when anchored is required:** dates can drift.
- **Using `Period.ofDays(1)` to represent exactly 24 elapsed hours:** breaks across DST.
- **Using `Period.ofDays(10)` for 10 business days:** Period counts calendar days; business days require a holiday calendar.
- **Ignoring people born on Feb 29:** requires an explicit anniversary or legal-age policy.
- **Using identity (`==`) to compare Periods:** objects are value-based; use `equals`.
- **Storing due terms solely as a due timestamp:** loses the underlying rule if you don't store the anchor date and Period/policy.
- **Failing to catch parse errors or overflow:** external input can cause `DateTimeParseException`, `ArithmeticException`, or `DateTimeException`.

## 18. Checklist Before Shipping to Production

**Data:** Are year/month/day clearly meaningful? Are negative or zero values allowed? Should years/months be normalized before saving? Are large numbers and parsed input validated?

**Problem:** Do you need an exact calendar amount, an exact number of elapsed hours, or a specific `Instant`? Is the start date known? Is the end date inclusive per the contract?

**Boundaries:** Test days 28/29/30/31, leap February, Feb 29, and year-end transitions. For recurring terms, is it anchored or chained? If the due date is not a business day, is there a roll-forward/roll-back rule?

**Time zones:** If local times are involved, is there a `ZoneId`? If exact real duration is required, have you used `Duration` and tested across DST?

**Testing:** Use fixed dates and `Clock.fixed` when "today" is needed; avoid tests shifting with the server's clock or timezone. Verify results against business requirements, not merely that parsing succeeded.

**Storage/API:** You can use `P1Y2M3D` strings or three numeric fields with a clear contract. Do not convert months to milliseconds. If the database has an `INTERVAL` type, verify the driver's contract and mapping rather than assuming all databases behave identically.

## 19. Exercises with Answers

**1. What does `Period.ofWeeks(2)` print?** `P14D`; weeks are converted into days.

**2. Are `P15M` and `P1Y3M` equal according to `equals`?** No when compared directly; you can call `normalized` before comparing years/months.

**3. Does `normalized` convert 40 days into 1 month and 10 days?** No; days remain unchanged.

**4. What date do you get by adding one month to 2025-01-31?** `2025-02-28`; adding 30 days gives `2025-03-02`.

**5. What is `Period.between(2024-01-31, 2024-02-29)`?** `P29D`, whereas `MONTHS.between` is `0` and `DAYS.between` is `29`.

**6. Why does adding `P1Y1M` from 2020-02-29 differ from `plusYears` then `plusMonths`?** Combined addition yields `2021-03-29`, while step-by-step addition yields `2021-03-28` because Feb 29 is clamped in the first step.

**7. Starting from Jan 31, how does the second anchored vs. chained renewal differ?** Anchored is Mar 31, chained is Mar 28; a policy must be chosen.

**8. Should you use `getDays` to get the total days of `P1Y2M3D`?** No; you need an anchor date, compute the end date, and use `DAYS.between`.

**9. What is `isNegative` of `P1Y-2M3D`?** `true`, because one field is negative.

**10. Is a one-day Period across DST always 24 hours?** No; for example, Paris gives 23 elapsed hours on the spring transition day.

**11. Should you calculate a 90-minute timeout with Period?** Use `Duration.ofMinutes(90)`.

**12. Can `Period.getYears` be used to settle every legal age rule?** No; especially for those born on Feb 29, a policy must be specified.

## 20. Summary and Official Documentation

1. **Period** is a calendar year/month/day amount in ISO calendar, current since Java 8.
2. **Period differs from Duration**: months and years do not have a fixed number of seconds.
3. **Period.between** returns Y/M/D; getters only read individual components.
4. **toTotalMonths** ignores days; **normalized** only adjusts years/months.
5. **Period.ofWeeks** stores days; **P1M** is a month, **PT1M** is a minute in Duration.
6. **Period.equals** compares all three fields; P12M does not equal P1Y unless normalized.
7. **LocalDate.plus(period)** handles short months and leap years; combined addition differs from step-by-step addition.
8. **Monthly renewals** require choosing explicitly between anchored and chained behavior.
9. **Period.ofDays(1)** across DST can differ from 24 elapsed hours.
10. **Age, business days, and contract boundaries** require additional business rules.

**Current Oracle Java SE 25 official documentation:**

- Period: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Period.html
- LocalDate: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html
- Duration: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Duration.html
- ZonedDateTime: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html
- ChronoUnit: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/ChronoUnit.html
- YearMonth: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/YearMonth.html
- Package java.time: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/package-summary.html

**Version note:** all APIs used in both programs have been available since Java 8 and remain supported; the renewal program was compiled targeting Java 8, and the comprehensive program ran successfully on a modern JDK.

# Year, YearMonth, and MonthDay in Java: Modeling Partial Local Dates Correctly

## 1. Three Data Types for Three Distinct Needs

The `java.time` package (introduced in Java 8 and maintained in modern Java) does not force every calendar problem to store a full **year–month–day**. When the actual information only covers part of a date, use the corresponding type:

- **`Year`** represents **a year** in the ISO-8601 calendar, such as `2024`. Suitable for academic years, reporting years, manufacturing years, and leap-year checks.
- **`YearMonth`** represents **a year and a month**, such as `2024-02`. Suitable for monthly billing cycles, payroll periods, reporting periods, and monthly expiration dates.
- **`MonthDay`** represents **a month and a day without a year**, such as `--12-03`. Suitable for annual birthdays, anniversaries, or recurring calendar dates.
- **`LocalDate`** is the choice when you must know a **specific date** with all three components (year, month, and day), such as `2024-02-29`.

Choosing the right type lets your model express the **true precision of real-world data**, avoiding hacks like assigning Jan 01 to a "year", day 01 to a "month", or attaching the year 2000 to a "Feb 29 birthday" just to fit into `LocalDate`.

| Type | Actual components | `toString()` example | What is absent | Use cases |
| --- | --- | --- | --- | --- |
| `Year` | Year | `2024` | Month, day, time, time zone | Fiscal/academic year |
| `YearMonth` | Year + month | `2024-02` | Day, time, time zone | Monthly billing period |
| `MonthDay` | Month + day | `--02-29` | Year, time, time zone | Birthdays, anniversaries |
| `LocalDate` | Year + month + day | `2024-02-29` | Time of day, time zone | Cutoff date, appointment date |

**None of these types store time of day, a `ZoneId`, or an absolute point in time (`Instant`).** To represent "right now", you must consider a clock and time zone; calling `now()` only yields a **calendar value for the current moment**, without turning the object into a timestamp.

### 1.1. Composition Diagram

```text
Year.of(2024)             -> 2024
       |
       +-- atMonth(FEBRUARY)  -> YearMonth: 2024-02
                                     |
                                     +-- atDay(29)         -> LocalDate: 2024-02-29
                                     +-- atEndOfMonth()    -> LocalDate: 2024-02-29

MonthDay.of(2, 29)        -> --02-29
       |
       +-- atYear(2024)       -> LocalDate: 2024-02-29
       +-- atYear(2025)       -> LocalDate: 2025-02-28  (ADJUSTMENT RULE)
```

The last line is an especially important detail: `MonthDay.atYear` **does not throw an error** when combining Feb 29 with a non-leap year; it **adjusts it to Feb 28**. In contrast, `YearMonth.of(2025,2).atDay(29)` asks to construct an **invalid** specific date, so it throws `DateTimeException`. The two APIs are designed differently on purpose.

## 2. `Year`: Years, Leap Years, and Converting to a Specific Date

### 2.1. Creating and Reading `Year`

Main factories and methods:

```java
Year year = Year.of(2024);
int number = year.getValue();          // 2024
boolean leap = year.isLeap();          // true
int totalDays = year.length();         // 366

Year fromText = Year.parse("2024");   // 2024
Year fromDate = Year.from(LocalDate.of(2024, 6, 15)); // 2024
```

This is a snippet inside a method; it requires importing `java.time.Year` and `java.time.LocalDate`. `Year.of(int)` checks that the year is within the supported range; invalid input results in `DateTimeException`.

`Year.now()` uses the system clock and default time zone; `Year.now(ZoneId)` or `Year.now(Clock)` are appropriate when you need to control the time source. Do not hard-code the current year in tests if the test suite must be reproducible.

### 2.2. Leap Years in the ISO-8601 Calendar

`Year.isLeap(yearNumber)` (static) and `year.isLeap()` (instance) apply the proleptic Gregorian calendar:

1. Divisible by 4 is usually a leap year.
2. If divisible by 100, it is not a leap year.
3. If also divisible by 400, it is still a leap year.

```java
Year.isLeap(2024); // true
Year.isLeap(1900); // false
Year.isLeap(2000); // true
Year.of(2025).length(); // 365
```

Note: this rule is applied uniformly even to the distant past under the ISO model, and does **not** automatically replicate a country's historical calendar prior to its adoption of the Gregorian calendar. For historical data, choose the appropriate calendar system and context.

### 2.3. Year Includes Year 0 in the Proleptic ISO Calendar

`Year` is not restricted to positive years. Its typical supported range is `-999_999_999` to `999_999_999`. Under proleptic ISO year numbering, before year `1` comes year `0` and then year `-1`; this differs from conventional BCE/CE notation, which has no "year 0". Avoid writing parsers that accept only four digits or assuming years are always positive if your problem genuinely handles years outside the common range.

### 2.4. Adding/Subtracting Years Returns a New Object

`Year` is **immutable**. Transformation methods do not modify the existing instance:

```java
Year start = Year.of(2024);
Year following = start.plusYears(1);  // 2025
Year previous = start.minusYears(1); // 2023
// start is still 2024
```

Near the minimum/maximum year bounds, addition can fail due to out-of-range overflow; do not treat `plusYears` as unbounded addition.

### 2.5. Combining `Year` with Other Components

```java
Year y = Year.of(2024);

YearMonth period = y.atMonth(Month.FEBRUARY); // 2024-02
LocalDate date = y.atMonth(Month.FEBRUARY).atDay(29);
// 2024-02-29

LocalDate day60 = y.atDay(60);
// 2024-02-29 (because 2024 is a leap year)
```

`Year.atMonth(int)` and `Year.atMonth(Month)` produce a `YearMonth`. `Year.atDay(int)` creates a `LocalDate` by **day of the year**, so `atDay(366)` is valid only for leap years.

`Year.isValidMonthDay(MonthDay)` returns `true` or `false` without creating a specific date; this is the right check when combining a month-day with a year.

## 3. `YearMonth`: Representing a Monthly Period

### 3.1. Creating, Reading Year/Month, and Comparing

```java
YearMonth period = YearMonth.of(2024, 2);
// 2024-02

int year = period.getYear();          // 2024
int monthNumber = period.getMonthValue(); // 2
Month monthEnum = period.getMonth();  // FEBRUARY

YearMonth parsed = YearMonth.parse("2024-02");
boolean same = period.equals(parsed); // true

boolean earlier = period.isBefore(YearMonth.of(2024, 3));
// true
```

`YearMonth` fits when data is meaningful at the **calendar-month** level, such as "February 2024 report" or "valid through 09/2027". It holds no default day for comparison; explicitly choose the start or end day when a `LocalDate` is needed.

### 3.2. Checking How Many Days Are in a Month

```java
YearMonth febLeap = YearMonth.of(2024, 2);
YearMonth febNormal = YearMonth.of(2025, 2);

int days2024 = febLeap.lengthOfMonth();       // 29
int days2025 = febNormal.lengthOfMonth();     // 28
boolean leap2024 = febLeap.isLeapYear();      // true
boolean day29Valid = febNormal.isValidDay(29); // false
```

`lengthOfMonth()` returns 28, 29, 30, or 31 depending on month and year. `lengthOfYear()` returns 365 or 366. Do not hard-code that February always has 28 days or that "every year divisible by 4 is a leap year".

### 3.3. Start of Month, End of Month, and Valid Days

```java
LocalDate first = febLeap.atDay(1);       // 2024-02-01
LocalDate last = febLeap.atEndOfMonth();  // 2024-02-29
LocalDate aDay = febLeap.atDay(29);       // 2024-02-29
```

`atDay(day)` requires the day to be **valid in the known year-month**. For example:

```java
YearMonth feb2025 = YearMonth.of(2025, 2);

// DateTimeException: February 2025 only has 28 days.
// LocalDate bad = feb2025.atDay(29);

if (feb2025.isValidDay(29)) {
    LocalDate allowed = feb2025.atDay(29);
}
```

When you only need the last day of an accounting period, `atEndOfMonth()` is clearer and safer than picking day `31` and hoping a library adjusts it.

### 3.4. Adding Months Across Year Boundaries

```java
YearMonth november = YearMonth.of(2024, 11);
YearMonth afterThree = november.plusMonths(3);
// 2025-02

YearMonth earlier = afterThree.minusMonths(12);
// 2024-02
```

`plusMonths`, `minusMonths`, and `plusYears` return immutable copies; the library correctly handles rolling from month 12 to month 1 as well as negative years and year 0 in the ISO calendar. Avoid incrementing `monthNumber++` and writing manual year-rollover logic when `YearMonth` already exists.

### 3.5. Distance Between Two Monthly Periods

`YearMonth` supports counting months via `until` with `ChronoUnit.MONTHS`:

```java
YearMonth first = YearMonth.of(2024, 2);
YearMonth later = YearMonth.of(2025, 5);

long months = first.until(later, ChronoUnit.MONTHS);
// 15
```

This is the number of **calendar months** between two year-months, not days divided by 30. For a business range that includes both the first and last month, the period count may be `months + 1` — only when inclusive endpoints are actually specified. State clearly whether ranges are half-open or closed to prevent off-by-one-month bugs.

### 3.6. Selecting a Reporting Period

```java
YearMonth candidate = YearMonth.of(2025, 2);
YearMonth from = YearMonth.of(2024, 11);
YearMonth to = YearMonth.of(2025, 3);

boolean withinInclusive =
    !candidate.isBefore(from) && !candidate.isAfter(to);
// true
```

If a system models periods as `YearMonth`, the code avoids concatenating strings like `"2025-02"` and comparing them lexicographically. When persisting data, standardize on ISO year-month format (`yyyy-MM` in common notation; use pattern `uuuu-MM` when building formatters) to avoid missing leading zeros.

## 4. `MonthDay`: Annual Recurring Dates Without a Year

### 4.1. Creating and Reading Month-Day

```java
MonthDay birthday = MonthDay.of(12, 3);
// --12-03

MonthDay leapDay = MonthDay.of(Month.FEBRUARY, 29);
// --02-29

Month month = birthday.getMonth(); // DECEMBER
int monthValue = birthday.getMonthValue(); // 12
int dayValue = birthday.getDayOfMonth(); // 3
```

`MonthDay` uses the default ISO format `--MM-dd`, with **two leading hyphens** because there is no year. That is the standard month-day representation, not an input error.

An interesting detail: `MonthDay.of(2,29)` is **valid** even without knowing the year, because leap years contain that date. In contrast, `MonthDay.of(2,30)` or `MonthDay.of(4,31)` is **invalid in every year**, so they throw `DateTimeException`.

### 4.2. `MonthDay` Does Not Support Adding Days/Months Like `LocalDate`

`MonthDay` implements `TemporalAccessor` and `TemporalAdjuster`, **not** `Temporal`. Reason: without a year, adding days across Feb 29 would be ambiguous on the calendar. Hence there are no `plusDays` or `plusMonths` methods directly on `MonthDay`.

If you need "30 days after an anniversary", you must choose a specific year and a leap-day policy, convert to `LocalDate`, and then call `plusDays(30)`. That is a business decision, not something `MonthDay` infers on its own.

### 4.3. Checking Whether Feb 29 Appears in a Chosen Year

```java
MonthDay leapBirthday = MonthDay.of(2, 29);

boolean valid2024 = leapBirthday.isValidYear(2024); // true
boolean valid2025 = leapBirthday.isValidYear(2025); // false

boolean yearCheck =
    Year.of(2025).isValidMonthDay(leapBirthday); // false
```

`isValidYear(int)` is especially useful for Feb 29 birthdays: "Does this anniversary occur on that exact month-day in this specific year?".

### 4.4. Big Pitfall: `MonthDay.atYear(2025)` Returns Feb 28 Instead of Throwing

```java
MonthDay leapBirthday = MonthDay.of(2, 29);

LocalDate onLeapYear = leapBirthday.atYear(2024);
// 2024-02-29

LocalDate onNormalYear = leapBirthday.atYear(2025);
// 2025-02-28 (intentional adjustment)
```

`atYear` has a rule that **clamps** Feb 29 to Feb 28 in non-leap years. Likewise, `Year.of(2025).atMonthDay(leapBirthday)` returns `2025-02-28`.

This **does not mean** every birthday system should use Feb 28 in common years. There are at least three acceptable policies depending on requirements:

1. **Feb 28**: the anniversary falls at the end of February in non-leap years.
2. **Mar 01**: the anniversary is observed at the start of March in non-leap years.
3. **Feb 29 only**: the event occurs only in leap years.

`MonthDay.atYear` supports the **Feb 28** policy by default. If business rules require **Mar 01** or **leap years only**, check `isValidYear` and handle it explicitly rather than hard-coding an unstated default in code.

### 4.5. Comparing `MonthDay`

`MonthDay` supports `compareTo`, `isBefore`, and `isAfter`, ordered by **month first, day second**. For example, `--03-01` comes after `--02-29`.

However, when filtering annual recurring dates, watch out for **wrapping around the new year**. A range like "Dec 20 to Jan 10" cannot be checked simply with `from <= x <= to` on `MonthDay`, because it wraps across year-end. You can write:

```java
MonthDay from = MonthDay.of(12, 20);
MonthDay to = MonthDay.of(1, 10);
MonthDay x = MonthDay.of(1, 5);

boolean wrapsYear = from.isAfter(to);
boolean inside = wrapsYear
    ? !x.isBefore(from) || !x.isAfter(to)
    : !x.isBefore(from) && !x.isAfter(to);
// true
```

This snippet requires importing `MonthDay`. In the expression above, `&&` has higher precedence than `||`; use explicit parentheses if business rules become complex. Do not use arbitrary formatted `String` comparisons instead of calendar types.

## 5. Converting Between `Year`, `YearMonth`, `MonthDay`, and `LocalDate`

### 5.1. Extracting Parts from `LocalDate`

```java
LocalDate fullDate = LocalDate.of(2024, 12, 3);

Year year = Year.from(fullDate);           // 2024
YearMonth period = YearMonth.from(fullDate); // 2024-12
MonthDay anniversary = MonthDay.from(fullDate); // --12-03
```

This operation **drops precision**. `Year.from` extracts the year; `YearMonth.from` extracts year and month; `MonthDay.from` extracts month and day. Not every `TemporalAccessor` contains all required fields:

- `YearMonth.from(Year.of(2024))` cannot infer the month.
- `MonthDay.from(YearMonth.of(2024,2))` cannot infer the day.
- `Year.from(MonthDay.of(2,29))` cannot infer the year.

When a required field is missing, `from` can throw `DateTimeException`. Never invent a default month/day and claim the value was derived from the source data.

### 5.2. Combining Parts into a Full Date

```java
Year year = Year.of(2024);
YearMonth period = year.atMonth(Month.FEBRUARY);
LocalDate fullDate = period.atDay(29); // 2024-02-29

MonthDay monthDay = MonthDay.of(12, 3);
LocalDate eventDate = monthDay.atYear(2024); // 2024-12-03
```

Only after assembling year, month, and day and choosing a leap-day policy do you have a specific `LocalDate`. For long-term storage, avoid mixing `YearMonth` into a column meaning "actual expiration date" if the system needs an exact ending instant.

### 5.3. Expiration Month vs. Expiration Date

A card printed with `09/2027` typically means an **expiration month**, without a specific day on the card. `YearMonth.of(2027,9)` stores that faithfully. If the organization's rule is "expires at the end of the last day of the month", you can compute:

```java
YearMonth expiryMonth = YearMonth.of(2027, 9);
LocalDate lastValidDate = expiryMonth.atEndOfMonth();
// 2027-09-30
```

However, **do not** automatically turn `lastValidDate` into UTC end-of-day. To compare timestamps or evaluate expiration in a time zone, add a `ZoneId`, a time boundary, and an appropriate inclusive/exclusive rule.

## 6. Parsing, Formatting, and Input Validation

### 6.1. Default ISO Forms

Common parses:

```java
Year y = Year.parse("2024");
YearMonth ym = YearMonth.parse("2024-02");
MonthDay md = MonthDay.parse("--02-29");

System.out.println(y);  // 2024
System.out.println(ym); // 2024-02
System.out.println(md); // --02-29
```

These snippets require importing `java.time.Year`, `YearMonth`, and `MonthDay`. Default `YearMonth.parse` expects a two-digit month like `02`; `MonthDay.parse` expects the two leading `--` hyphens. Do not treat `"2024/2"` or `"02-29"` as default ISO formats.

### 6.2. Custom `DateTimeFormatter`

```java
DateTimeFormatter yearMonthPattern =
    DateTimeFormatter.ofPattern("uuuu/MM");

YearMonth period =
    YearMonth.parse("2024/02", yearMonthPattern);

String formattedPeriod = period.format(yearMonthPattern);
// 2024/02

DateTimeFormatter monthDayPattern =
    DateTimeFormatter.ofPattern("MM/dd");

String formattedBirthday =
    MonthDay.of(2, 29).format(monthDayPattern);
// 02/29
```

Note that `u` and `y` have different meanings in patterns: `u` is **proleptic year**, whereas `y` is **year-of-era**. For ISO rules and code that must handle year 0 or negative years, `uuuu` usually expresses the intent better. Do not use `mm` to represent **month**: in `DateTimeFormatter`, `M` is month while `m` is **minute**.

For multi-region/multi-language applications, you can choose a `Locale` and matching formatter, though machine-readable system inputs should define a clear standard format rather than relying on the default locale.

### 6.3. Do Not Manually Split Strings to Check Calendar Validity

A common mistake is receiving `"2025-02"` and hard-coding "February always has 28 days" or comparing `'2'` without zero-padding. `YearMonth.parse` + `isValidDay` already provide a reliable calendar contract.

When parsing fails, `DateTimeParseException` (a subtype of `DateTimeException`) lets the UI layer report invalid input. Do not silently replace malformed input with the current month unless business rules permit it.

## 7. Immutability, Value-Based Semantics, and Thread Safety

`Year`, `YearMonth`, and `MonthDay` are all **immutable**, **thread-safe**, and **value-based classes**:

- All supported `plus...`, `minus...`, and `with...` operations return an **object with a new value**, without mutating the original value.
- Equal values should be compared with `equals()`, not the reference operator `==` as a business criterion.
- Do not use them as **monitors** for `synchronized(...)`, and do not rely on `System.identityHashCode` or whether a JDK reuses instances.
- They can be used as fields in immutable objects or keys in `Map`/`Set` under their `equals` and `hashCode` contracts.

```java
YearMonth a = YearMonth.of(2024, 2);
YearMonth b = YearMonth.parse("2024-02");

boolean sameValue = a.equals(b); // true
// Do not use a == b to conclude values are equal.
```

For ordering, `Year`/`YearMonth`/`MonthDay` implement `Comparable` or provide helpers like `isBefore`/`isAfter` where supported. Do not use `YearMonth.isBefore` to compare specific days within a month, because the object itself **has no day**.

## 8. Comparing and Sorting Temporal Values

### 8.1. `Year` and `YearMonth` Have Natural Order

`Year.compareTo` compares numeric years; `YearMonth.compareTo` compares **year first, then month**. Therefore:

```java
boolean ordered =
    YearMonth.of(2024, 12).isBefore(YearMonth.of(2025, 1));
// true
```

For `List<YearMonth>`, you can call `Collections.sort(list)` or `list.sort(Comparator.naturalOrder())`, because `YearMonth` implements `Comparable<YearMonth>`. For descending order, use `Comparator.reverseOrder()`. That orders by monthly period, not by a day within the period.

### 8.2. `MonthDay` Cannot Determine an Event's Year

`MonthDay.of(12,31)` comes after `MonthDay.of(1,1)` within a calendar year. Yet if "the next occurrence from today" is evaluated in December, `01/01` might be closer than next year's `31/12` or vice versa. To compute the nearest date, you must pair it with **a specific year**, account for year boundaries, and apply a Feb 29 policy.

Do not use `monthDayA.compareTo(monthDayB)` to compute the **number of days** between two events; it returns an ordering sign/value, not a day count.

## 9. Feb 29 Birthdays: Designing Policy Instead of Relying on Defaults

### 9.1. Feb 28 Policy

If the application chooses **Feb 28 in non-leap years**, you can use:

```java
MonthDay birthday = MonthDay.of(2, 29);
LocalDate event2025 = birthday.atYear(2025);
// 2025-02-28
```

This behavior is built into `MonthDay.atYear`. Use it only when business rules actually specify **Feb 28**, rather than treating it as a universal legal rule across all jurisdictions.

### 9.2. Mar 01 Policy

If you choose **Mar 01 in common years**, check:

```java
MonthDay birthday = MonthDay.of(2, 29);
int targetYear = 2025;

LocalDate event = birthday.isValidYear(targetYear)
    ? birthday.atYear(targetYear)
    : LocalDate.of(targetYear, 3, 1);
// 2025-03-01
```

For any birthday other than Feb 29, `isValidYear` is always `true` because `MonthDay.of` guarantees the month and day are valid in at least one year.

### 9.3. Leap-Years-Only Policy

If the event is held **only when Feb 29 actually exists**, skipping common years:

```java
MonthDay leapBirthday = MonthDay.of(2, 29);
LocalDate reference = LocalDate.of(2025, 3, 1);
int y = reference.getYear();

while (!leapBirthday.isValidYear(y)
       || leapBirthday.atYear(y).isBefore(reference)) {
    y++;
}
LocalDate nextRealLeapDay = leapBirthday.atYear(y);
// 2028-02-29
```

This is a snippet inside a method (import `MonthDay`, `LocalDate`). In long-running systems, handle the maximum year bound and specify what happens if no occurrence exists within the allowed range so the loop cannot overflow past `Year.MAX_VALUE`. The complete runnable example in Section 11 includes a helper for this policy.

### 9.4. A Birth Date Itself Often Needs **the Year** Stored

`MonthDay` fits when you only need a **recurring anniversary date**. Personal profiles, legal age checks, actual birth dates, or exact reporting normally require a full **`LocalDate`**, and cannot be replaced by `MonthDay` if losing the birth year is unacceptable. You can derive `MonthDay.from(dateOfBirth)` when displaying annual birthdays while keeping `LocalDate` as the source of truth.

## 10. `now()`, `ZoneId`, and `Clock`: Local Does Not Mean Ignoring Time Zones When Reading "Now"

`Year`, `YearMonth`, and `MonthDay` do not store a `ZoneId`, yet calling `now()` must determine **which region's current date** is being read. One `Instant` can still be Feb 28 in UTC while already Feb 29 in Asia.

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Year currentYear = Year.now(zone);
YearMonth currentPeriod = YearMonth.now(zone);
MonthDay todayMonthDay = MonthDay.now(zone);
```

This is valid code inside a method importing the `java.time` classes. Its values depend on the actual runtime clock, so there is **no fixed stdout**.

### 10.1. Setting a Fixed Clock for Unit Tests

```java
Clock fixed = Clock.fixed(
    Instant.parse("2024-02-28T18:00:00Z"),
    ZoneId.of("Asia/Ho_Chi_Minh")
);

LocalDate today = LocalDate.now(fixed); // 2024-02-29
Year year = Year.now(fixed);           // 2024
YearMonth ym = YearMonth.now(fixed);    // 2024-02
MonthDay md = MonthDay.now(fixed);      // --02-29
```

`18:00 UTC` plus `07:00` in `Asia/Ho_Chi_Minh` is `01:00` on `2024-02-29`. This is why you should not write unit tests like `assertEquals(Year.of(2024), Year.now())`: it only passes when actually run in 2024. Injecting `Clock` into code that depends on "now" makes tests cleanly reproducible.

### 10.2. Convert to a Real Instant Only When You Have Enough Information

For example, `YearMonth.of(2027,9)` specifies neither day, time, nor time zone to become an `Instant`. Only when business rules state "expires at the start of the next month in a specific time zone" can you express it as a half-open boundary:

```java
YearMonth expiry = YearMonth.of(2027, 9);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant expiresAtExclusive = expiry.plusMonths(1)
    .atDay(1)
    .atStartOfDay(zone)
    .toInstant();
```

Here `expiresAtExclusive` is the **start of October 2027** in the selected region; the item is expired when `nowInstant >= expiresAtExclusive`. Avoid using `atTime(23,59,59,999...)` to approximate "end of day" when half-open interval semantics are clearer and safer, especially across time zones with clock-change rules.

## 11. Complete Java Program (Java 8-Compatible)

The example below demonstrates **all three types**, leap-year checks, valid-day checks, the difference between `atDay` and `atYear`, parsing/formatting, month distance, anniversary policies, and a fixed `Clock`. The code does not depend on the actual date of execution.

Save to **YearYearMonthMonthDayDemo.java**:

```java
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.Month;
import java.time.MonthDay;
import java.time.Year;
import java.time.YearMonth;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;

public class YearYearMonthMonthDayDemo {
    static LocalDate nextExistingAnniversary(
            MonthDay recurring, LocalDate reference) {
        int year = reference.getYear();
        while (year <= Year.MAX_VALUE) {
            if (recurring.isValidYear(year)) {
                LocalDate candidate = recurring.atYear(year);
                if (!candidate.isBefore(reference)) {
                    return candidate;
                }
            }
            if (year == Year.MAX_VALUE) {
                break;
            }
            year++;
        }
        throw new DateTimeException("No anniversary in supported years");
    }

    public static void main(String[] args) {
        Year year = Year.of(2024);
        System.out.println("Year: " + year
            + ", leap=" + year.isLeap()
            + ", days=" + year.length());
        System.out.println("1900 leap=" + Year.isLeap(1900)
            + ", 2000 leap=" + Year.isLeap(2000));
        System.out.println("Year.atDay(60): " + year.atDay(60));
        System.out.println("Year.atMonth(DECEMBER): "
            + year.atMonth(Month.DECEMBER));

        YearMonth feb = YearMonth.of(2024, Month.FEBRUARY);
        YearMonth nonLeapFeb = feb.plusYears(1);
        System.out.println("YearMonth: " + feb
            + ", length=" + feb.lengthOfMonth());
        System.out.println("2025-02 length: "
            + nonLeapFeb.lengthOfMonth());
        System.out.println("Feb end: " + feb.atEndOfMonth());
        System.out.println("Plus 13 months: " + feb.plusMonths(13));
        System.out.println("Months until 2025-05: "
            + feb.until(YearMonth.of(2025, 5), ChronoUnit.MONTHS));
        System.out.println("2024-02 day29 valid: "
            + feb.isValidDay(29));
        System.out.println("2025-02 day29 valid: "
            + nonLeapFeb.isValidDay(29));

        MonthDay leapDay = MonthDay.of(2, 29);
        System.out.println("MonthDay: " + leapDay);
        System.out.println("MonthDay valid2024="
            + leapDay.isValidYear(2024) + ", valid2025="
            + leapDay.isValidYear(2025));
        System.out.println("MonthDay.atYear(2025): "
            + leapDay.atYear(2025));
        System.out.println("Year(2025) valid MonthDay: "
            + Year.of(2025).isValidMonthDay(leapDay));

        boolean invalidAtDayThrows = false;
        try {
            nonLeapFeb.atDay(29);
        } catch (DateTimeException exception) {
            invalidAtDayThrows = true;
        }
        System.out.println("YearMonth.atDay invalid throws: "
            + invalidAtDayThrows);

        System.out.println("Year.parse: " + Year.parse("2030"));
        System.out.println("YearMonth.parse: "
            + YearMonth.parse("2030-07"));
        System.out.println("MonthDay.parse: "
            + MonthDay.parse("--12-03"));

        DateTimeFormatter periodFormat =
            DateTimeFormatter.ofPattern("uuuu/MM");
        DateTimeFormatter anniversaryFormat =
            DateTimeFormatter.ofPattern("MM/dd");
        System.out.println("Custom format: "
            + feb.format(periodFormat) + " | "
            + leapDay.format(anniversaryFormat));
        System.out.println("MonthDay.from: "
            + MonthDay.from(LocalDate.of(2026, 12, 3)));

        LocalDate reference = LocalDate.of(2025, 3, 1);
        System.out.println("Next real leap anniversary: "
            + nextExistingAnniversary(leapDay, reference));
        System.out.println("Feb 28 fallback: "
            + leapDay.atYear(2025));

        Clock clock = Clock.fixed(
            Instant.parse("2024-02-28T18:00:00Z"),
            ZoneId.of("Asia/Ho_Chi_Minh")
        );
        System.out.println("Fixed local date: "
            + LocalDate.now(clock));
        System.out.println("Fixed Year/YearMonth/MonthDay: "
            + Year.now(clock) + " / " + YearMonth.now(clock)
            + " / " + MonthDay.now(clock));

        System.out.println("YearMonth value equality: "
            + feb.equals(YearMonth.parse("2024-02")));
    }
}
```

Compile and run from the directory containing the file:

```bash
javac -encoding UTF-8 YearYearMonthMonthDayDemo.java
java YearYearMonthMonthDayDemo
```

**Exact Stdout:**

```text
Year: 2024, leap=true, days=366
1900 leap=false, 2000 leap=true
Year.atDay(60): 2024-02-29
Year.atMonth(DECEMBER): 2024-12
YearMonth: 2024-02, length=29
2025-02 length: 28
Feb end: 2024-02-29
Plus 13 months: 2025-03
Months until 2025-05: 15
2024-02 day29 valid: true
2025-02 day29 valid: false
MonthDay: --02-29
MonthDay valid2024=true, valid2025=false
MonthDay.atYear(2025): 2025-02-28
Year(2025) valid MonthDay: false
YearMonth.atDay invalid throws: true
Year.parse: 2030
YearMonth.parse: 2030-07
MonthDay.parse: --12-03
Custom format: 2024/02 | 02/29
MonthDay.from: --12-03
Next real leap anniversary: 2028-02-29
Feb 28 fallback: 2025-02-28
Fixed local date: 2024-02-29
Fixed Year/YearMonth/MonthDay: 2024 / 2024-02 / --02-29
YearMonth value equality: true
```

### 11.1. Why Are These Results Reliable?

1. `2024` is divisible by 4 and not by 100 so it is a leap year; `1900` is divisible by 100 and not by 400 so it is not; `2000` is divisible by 400 so it is a leap year.
2. A leap year has day `60` as `Feb 29`; February 2024 has 29 days whereas February 2025 has only 28.
3. `2024-02` plus 13 months becomes `2025-03`; up to `2025-05` is 15 calendar months.
4. `MonthDay.of(2,29)` is valid **without a year**; `isValidYear(2025)` returns `false`.
5. `MonthDay.atYear(2025)` **adjusts** to `2025-02-28`, whereas `YearMonth.of(2025,2).atDay(29)` throws `DateTimeException`. The program prints only a `boolean` for the exception check, without depending on the JDK's exception message text.
6. The ISO parsers accept strings with standard length and separators; custom formatters handle months and proleptic years cleanly.
7. `nextExistingAnniversary` only considers years where `MonthDay` is valid; for Feb 29 starting from `2025-03-01`, the next actual date is `2028-02-29`. The code demonstrates checking `Year`'s maximum bound before incrementing the year.
8. `Clock.fixed` creates a reproducible point in time: `2024-02-28T18:00:00Z` corresponds to `2024-02-29` in `Asia/Ho_Chi_Minh`; `Year`, `YearMonth`, and `MonthDay` stay consistent under the same Clock.
9. Two `YearMonth` objects representing the same year-month are equal via `equals`, without needing `==`.

## 12. Common Mistakes and How to Avoid Them

### 12.1. Using `LocalDate` When Data Has No Day

`LocalDate.of(2024,2,1)` stores **February 01**, not the concept "the whole month of February 2024". If an API stores a "monthly period", use `YearMonth` to avoid misleading consumers into thinking day `1` is real data.

### 12.2. Failing to Handle Feb 29 in Common Years

`MonthDay.atYear` silently adjusts to Feb 28 **by API contract**, so the result might violate your application's birthday/anniversary policy. Use `isValidYear` to distinguish among Feb 28, Mar 01, and "leap years only" policies.

### 12.3. Equating `atYear` with `atDay`

`YearMonth.of(2025,2).atDay(29)` throws an exception because an invalid day was requested; `MonthDay.of(2,29).atYear(2025)` returns Feb 28. The two APIs follow different rules and are not mechanically interchangeable.

### 12.4. Mixing Calendar Years with Absolute Instants

`YearMonth` is a "year-month" in the ISO calendar, not a timestamp. Do not compare `YearMonth.now()` with an `Instant` without defining a time zone, day, and specific period cutoff.

### 12.5. Using Real Time to Test Date Calculations

`Year.now()` depends on the environment. If tests need deterministic results, pass `Clock.fixed` to avoid depending on the execution date or default time zone.

### 12.6. Formatting with Wrong Case in Patterns

`MM` is month; `mm` is minute. `uuuu` is proleptic year and `yyyy` is year-of-era; these patterns are not completely equivalent for year 0 or negative years. Validate inputs and outputs explicitly.

### 12.7. Handling Month Ranges Using a Fixed Day Count

Do not divide days by 30 to infer financial months. `YearMonth.plusMonths` and `YearMonth.until(..., MONTHS)` express calendar months accurately and handle year boundaries.

### 12.8. Comparing Value-Based Objects with `==` or Using Them as Locks

`Year`, `YearMonth`, and `MonthDay` are value-based. Use `equals` for equality, and avoid `synchronized(yearMonth)` or decisions based on identity.

### 12.9. Assuming `MonthDay` Can Add Days Independently

`MonthDay` knows no year; to add days, you must produce a `LocalDate` by selecting a year according to your rules. Do not write utilities assuming `MonthDay.plusDays` exists.

### 12.10. Using `YearMonth` or `MonthDay` to Represent an Actual Birth Date

`YearMonth` drops the day; `MonthDay` drops the year. If you need to know someone's age or full birth date, store `LocalDate` and extract parts only for reporting or display.

## 13. Which Type to Choose for Your Problem?

| Requirement | Recommended type | Notes |
| --- | --- | --- |
| Manufacturing year, admission year | `Year` | Do not invent fake month/day. |
| Settlement month, payroll month | `YearMonth` | Use `plusMonths` when advancing periods. |
| Annual recurring birthday | `MonthDay` | Define a policy for Feb 29. |
| Full birth date for age verification | `LocalDate` | Do not lose year or day. |
| Monthly report start/end dates | `YearMonth` for the period, `LocalDate` when boundaries are needed | `atDay(1)` and `atEndOfMonth()`. |
| End-of-month expiration in a time zone | `YearMonth` + `ZoneId` to build boundaries | Choose a clear half-open range. |
| Leap-year check | `Year.isLeap()` / `Year.isLeap(int)` | Avoid rewriting the rule manually if unnecessary. |
| Getting the Nth day of a year | `Year.atDay(N)` | `366` is valid only in leap years. |
| Checking if Feb 29 exists in year X | `MonthDay.isValidYear(X)` | Distinct from `atYear`, which may clamp. |
| Checking whether month A is before month B | `YearMonth.isBefore/isAfter` | Contains no day information. |
| Checking if a specific day is valid in a month | `YearMonth.isValidDay(day)` | `atDay` throws an exception when invalid. |
| Tests involving "today" | `Clock.fixed` with `now(clock)` | Result does not depend on runtime. |

## 14. Self-Practice Questions with Answers

1. **What does `Year.of(1900).isLeap()` return?** `false`, because 1900 is divisible by 100 but not by 400.
2. **What does `Year.of(2000).isLeap()` return?** `true`, because 2000 is divisible by 400.
3. **What date does `YearMonth.of(2024,2).atEndOfMonth()` return?** `2024-02-29`.
4. **What does `YearMonth.of(2025,2).isValidDay(29)` return?** `false`.
5. **What does `MonthDay.of(2,29).isValidYear(2025)` return?** `false`.
6. **What does `MonthDay.of(2,29).atYear(2025)` return?** `2025-02-28` under the API's adjustment rule.
7. **What does `YearMonth.of(2025,2).atDay(29)` return?** Nothing: it throws `DateTimeException`.
8. **What does `YearMonth.of(2024,12).plusMonths(2)` return?** `2025-02`.
9. **Is `MonthDay.parse("02-29")` in the default format?** No; use `MonthDay.parse("--02-29")`.
10. **To store a payroll period "June 2026", should you store `LocalDate.of(2026,6,1)` or `YearMonth.of(2026,6)`?** `YearMonth` if the data does not genuinely have a day 01.
11. **Can an event from Dec 20 to Jan 10 be checked with `from <= day <= to`?** No, because the range crosses the year boundary; year-wrap logic is required.
12. **Why is `Clock.fixed` useful?** It fixes the instant and time zone, making `now(clock)` results reproducible in tests.
13. **Can you add 30 days directly to `MonthDay`?** No; choose a year and leap-day policy, then use `LocalDate.plusDays`.
14. **Is ISO year `0` valid for `Year`?** Yes; it uses the proleptic numbering system and must be distinguished from conventional historical year notation.

## 15. Official API Documentation (Still Applicable)

The classes in this article have existed since Java 8, are immutable and thread-safe, and remain maintained; refer to their contracts on modern JDKs:

- [`Year` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Year.html): `isLeap`, `length`, `atDay`, `atMonth`, `isValidMonthDay`, `atMonthDay`.
- [`YearMonth` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/YearMonth.html): `lengthOfMonth`, `isValidDay`, `atDay`, `atEndOfMonth`, `plusMonths`, and `until`.
- [`MonthDay` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/MonthDay.html): `isValidYear`, `atYear`, `compareTo`, and clamping Feb 29 to Feb 28.
- [`LocalDate` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDate.html): full year-month-day date.
- [`Clock` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html): controllable time source in unit tests.
- [`DateTimeFormatter` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html): `uuuu`, `yyyy`, `MM` patterns and parsing/formatting.
- [`ChronoUnit` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/temporal/ChronoUnit.html): `MONTHS` and temporal units.

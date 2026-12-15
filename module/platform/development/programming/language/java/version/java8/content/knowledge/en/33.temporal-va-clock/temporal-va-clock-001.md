# TemporalAccessor and Temporal in Java: Reading, Querying, and Adjusting Time Data

**Parent topic:** Temporal and Clock. **Focus:** The two core interfaces `java.time.temporal.TemporalAccessor` and `java.time.temporal.Temporal`. Learners need to distinguish **the ability to read temporal fields** from **the ability to adjust values by units or adjusters**, choose the right `TemporalField`, `TemporalUnit`, `TemporalQuery`, `TemporalAdjuster`, `TemporalAmount`, handle unsupported fields/units, and relate to `Clock` when needing to obtain "now".

These interfaces were introduced in **Java 8** and remain in the current Java SE API. The complete programs below use **Java 17+**, with `javac`/`java` commands and deterministic output. The standard library APIs used in this lesson are still present in JDK 27; legacy date-time classes are not needed to solve these tasks.

> **Key takeaway:** `Temporal extends TemporalAccessor`. **TemporalAccessor** is for reading information via `isSupported(field)`, `get/getLong`, `range`, `query`; **Temporal** adds `with`, `plus`, `minus`, `until`, and `isSupported(unit)`. However, a variable declared with type `TemporalAccessor` **cannot call `plus`** in Java even if the actual runtime object may be a `LocalDate`; choose the right interface based on method requirements. Neither interface is a **Clock**: `Clock` is a source providing the current instant, not a date–time for arithmetic.

## 1. Why Does java.time Have Two Interfaces?

Date-time types do not hold the same amount of information:

- `LocalDate` holds **year, month, day**, so it can compute "next month", "add 10 days", and "last day of month".
- `LocalTime` holds **hour, minute, second, nano**, so it can compute "add 30 minutes"; it cannot infer a year or calendar date.
- `YearMonth` holds **year and month**, can add months, but has no specific day of month.
- `MonthDay` holds only **month and day**, without a year, so it cannot fully decide how to "add one month" across Feb 29 without knowing the year.
- `Instant` represents a **UTC instant**, and can add appropriate duration units; it does not directly know "which month in local time" without choosing a time zone.

Therefore, Java provides two contract levels:

```text
java.time.temporal.TemporalAccessor
       |
       +-- java.time.temporal.Temporal
                 |
                 +-- LocalDate, LocalTime, LocalDateTime,
                     Instant, YearMonth, Year,
                     OffsetDateTime, ZonedDateTime, ...
```

The diagram above is an **illustration of interface relationships**, not an exhaustive list of implementing types. `MonthDay`, `Month`, and `DayOfWeek` can act as a `TemporalAccessor` even though they are **not a Temporal**. `DateTimeFormatter.parse(...)` can return a `TemporalAccessor` describing the parsing result, which is not necessarily a concrete object like `LocalDate`.

### 1.1. Quick Comparison Table

| Feature | `TemporalAccessor` | `Temporal` |
| --- | --- | --- |
| Available since | Java 8 | Java 8 |
| Inheritance | Base interface | `extends TemporalAccessor` |
| Read `ChronoField` value | `get` / `getLong` | Yes, inherited |
| Check if field exists | `isSupported(TemporalField)` | Yes, inherited |
| Read field bounds | `range(TemporalField)` | Yes, inherited |
| Custom query | `query(TemporalQuery<R>)` | Yes, inherited |
| Check if unit can be added | No unit overload | `isSupported(TemporalUnit)` |
| Set new field value | No | `with(TemporalField, long)` |
| Adjust by rule | No | `with(TemporalAdjuster)` |
| Add/subtract amount | No | `plus` / `minus` |
| Calculate units until another temporal | No | `until(Temporal, TemporalUnit)` |
| Example objects | `MonthDay`, `Month`, `DayOfWeek`, parser result | `LocalDate`, `LocalTime`, `YearMonth`, `Instant` |

**Do not infer "readable = adjustable".** `MonthDay.of(2, 29)` allows reading month/day, but does not inherently know which year to use to perform general day/month arithmetic consistently. `TemporalAccessor` allows expressing a model that only has readable information.

### 1.2. Does "Read-Only" Mean Every Implementation Is Immutable?

`TemporalAccessor` is a **read-only interface**, meaning its contract does not provide modification operations through the interface. That **does not turn every custom object implementing it into an immutable type**. Common classes in `java.time` such as `LocalDate`, `YearMonth`, `MonthDay`, and `Instant` are designed to be immutable. `Temporal` is described as "read-write access" at the framework level, but standard methods return an **adjusted value** rather than mutating the input object; per the `Temporal` contract, implementations must not modify the source object when applying calculations.

**Key point to remember:** `Temporal.with/plus/minus` are not in-place setters. You must capture the new result:

```java
LocalDate original = LocalDate.of(2024, 1, 31);
LocalDate changed = original.plusMonths(1);
// original is still 2024-01-31; changed is 2024-02-29
```

This is a **code snippet inside a method**, importing `java.time.LocalDate`.

## 2. TemporalAccessor: Five Core Methods

The `TemporalAccessor` API consists of:

```java
boolean isSupported(TemporalField field);
ValueRange range(TemporalField field);
int get(TemporalField field);
long getLong(TemporalField field);
<R> R query(TemporalQuery<R> query);
```

The snippet above shows **interface method signatures**, not a standalone Java program. Arguments passed in are typically constants from `ChronoField` or a `TemporalQuery`.

### 2.1. `isSupported(TemporalField)`

Returns true if the object supports reading the requested field:

```java
TemporalAccessor date = LocalDate.of(2024, 2, 29);

boolean hasYear = date.isSupported(ChronoField.YEAR);       // true
boolean hasHour = date.isSupported(ChronoField.HOUR_OF_DAY); // false
```

This is a snippet inside a method, importing `java.time.temporal.TemporalAccessor` and `ChronoField`. `LocalDate` has no time-of-day, so `HOUR_OF_DAY` cannot be read from it.

**Do not confuse with `Temporal.isSupported(TemporalUnit)`**: one overload checks a **field to read** such as `YEAR`, while the other checks a **unit that can be added/subtracted** such as `DAYS`, `MONTHS`, or `HOURS`.

### 2.2. `get(TemporalField)`

`get` returns an `int`. Suitable for fields within the `int` range, such as `YEAR`, `MONTH_OF_YEAR`, `DAY_OF_MONTH`, `HOUR_OF_DAY`, `DAY_OF_WEEK`.

```java
int year = date.get(ChronoField.YEAR);          // 2024
int month = date.get(ChronoField.MONTH_OF_YEAR); // 2
int day = date.get(ChronoField.DAY_OF_MONTH);    // 29
```

This is a snippet inside a method with variable `date` of type `TemporalAccessor` pointing to a `LocalDate`. An unsupported field may throw `UnsupportedTemporalTypeException` (which is a `DateTimeException`).

### 2.3. `getLong(TemporalField)` — Not Just for "Large" Numbers

`getLong` returns a `long`, used when a field may fall **outside the int range** or the field itself is designed to be safely accessed only via `getLong`.

For example, `ChronoField.EPOCH_DAY` on `LocalDate` and `ChronoField.INSTANT_SECONDS` on `Instant`:

```java
long epochDay = date.getLong(ChronoField.EPOCH_DAY);
long seconds = Instant.parse(
        "2024-02-29T00:00:00Z")
        .getLong(ChronoField.INSTANT_SECONDS);
```

**Important pitfall:** Even when `date.isSupported(EPOCH_DAY) == true` and the specific value does not yet exceed `int`, `date.get(EPOCH_DAY)` can still **throw an exception** because this field has a **valid range exceeding int**; use `getLong(EPOCH_DAY)`. Similarly, do not use `Instant.get(INSTANT_SECONDS)`; use `getLong`. Therefore, `isSupported(field) == true` **does not guarantee `get(field)` is always safe**. For a general field, `getLong` is usually the more robust choice.

### 2.4. `range(TemporalField)`

`range(field)` returns a `ValueRange` describing the valid range of values **for that specific object** when supported by the API. This is especially useful when the range varies by month/year:

```java
LocalDate feb = LocalDate.of(2024, 2, 15);
ValueRange range = feb.range(ChronoField.DAY_OF_MONTH);
// 1 - 29 in leap-year February 2024
```

This is a snippet inside a method, importing `java.time.temporal.ValueRange` and `ChronoField`. For February 2023, `LocalDate.of(2023,2,15).range(DAY_OF_MONTH)` yields 1–28. `ChronoField.DAY_OF_MONTH.range()` is more general and can describe 1–28/29/30/31; `temporal.range(field)` considers **the context of the specific temporal**.

`ValueRange.isValidValue(long)` is useful for checking input, but does not completely replace creating a valid date: relationships between fields, calendars, and business rules may require additional validation.

### 2.5. `query(TemporalQuery<R>)`

`query` accepts a query strategy, for example:

- `TemporalQueries.localDate()`: extracts `LocalDate` if possible.
- `TemporalQueries.localTime()`: extracts `LocalTime` if possible.
- `TemporalQueries.zone()` / `zoneId()`: finds the zone; **zoneId and zone are not synonymous** if only an offset is present.
- `TemporalQueries.offset()`: retrieves `ZoneOffset` if present.
- `TemporalQueries.chronology()`: queries the calendar system, may return `null`.
- `TemporalQueries.precision()`: smallest precision unit represented, may return `null`.

A `TemporalQuery` **is allowed to return null** when the data is absent. For example, `MonthDay` lacks year information to construct a `LocalDate`, so `MonthDay.of(2,29).query(TemporalQueries.localDate())` returns `null`. Do not force every query to return a full date.

## 3. Java 17+ Program: Reading Different TemporalAccessors

Create file **`TemporalAccessorReadDemo.java`**:

```java
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.MonthDay;
import java.time.temporal.ChronoField;
import java.time.temporal.Temporal;
import java.time.temporal.TemporalAccessor;
import java.time.temporal.TemporalQueries;

public class TemporalAccessorReadDemo {
    public static void main(String[] args) {
        TemporalAccessor date = LocalDate.of(2024, 2, 29);
        TemporalAccessor time = LocalTime.of(9, 30);
        TemporalAccessor monthDay = MonthDay.of(2, 29);
        TemporalAccessor instant =
                Instant.parse("2024-02-29T00:00:00Z");

        System.out.println("LocalDate year/month/day: "
                + date.get(ChronoField.YEAR) + "/"
                + date.get(ChronoField.MONTH_OF_YEAR) + "/"
                + date.get(ChronoField.DAY_OF_MONTH));

        System.out.println("LocalTime hour: "
                + time.get(ChronoField.HOUR_OF_DAY));
        System.out.println("LocalTime supports day: "
                + time.isSupported(ChronoField.DAY_OF_MONTH));
        System.out.println("MonthDay supports year: "
                + monthDay.isSupported(ChronoField.YEAR));
        System.out.println("MonthDay is Temporal: "
                + (monthDay instanceof Temporal));

        System.out.println("Instant epoch seconds: "
                + instant.getLong(ChronoField.INSTANT_SECONDS));
        System.out.println("LocalDate supports epoch day: "
                + date.isSupported(ChronoField.EPOCH_DAY));
        System.out.println("LocalDate epoch day: "
                + date.getLong(ChronoField.EPOCH_DAY));

        boolean intRejected = false;
        try {
            date.get(ChronoField.EPOCH_DAY);
        } catch (DateTimeException ex) {
            intRejected = true;
        }
        System.out.println("get(EPOCH_DAY) rejected: "
                + intRejected);

        System.out.println("Date precision: "
                + date.query(TemporalQueries.precision()));
        System.out.println("MonthDay precision: "
                + monthDay.query(TemporalQueries.precision()));
    }
}
```

Compile and run:

```bash
javac --release 17 TemporalAccessorReadDemo.java
java TemporalAccessorReadDemo
```

**Deterministic stdout:**

```text
LocalDate year/month/day: 2024/2/29
LocalTime hour: 9
LocalTime supports day: false
MonthDay supports year: false
MonthDay is Temporal: false
Instant epoch seconds: 1709164800
LocalDate supports epoch day: true
LocalDate epoch day: 19782
get(EPOCH_DAY) rejected: true
Date precision: Days
MonthDay precision: null
```

**What to understand:**

1. `LocalDate` supports year, month, and day, but contains no hour.
2. `LocalTime` has hour, but does not contain day of month.
3. `MonthDay` is a `TemporalAccessor`, **not** a `Temporal`, because it lacks a year to resolve general day/month arithmetic.
4. `Instant` holds seconds since the Unix epoch, but does not inherently have a regional year/month without combining with a zone.
5. `isSupported(EPOCH_DAY)` is true, yet `get(EPOCH_DAY)` is rejected; `getLong(EPOCH_DAY)` works.
6. Query results can be `null`; `MonthDay` does not have a time-unit precision like a full date/month/year to return via `TemporalQueries.precision()`.

## 4. Parsing into TemporalAccessor and Obtaining Concrete Types

`DateTimeFormatter.parse(CharSequence)` returns a `TemporalAccessor`, because a time string may contain **partial or multiple fields** without yet knowing the final Java type to construct.

Example:

```java
TemporalAccessor parsed =
        DateTimeFormatter.ISO_OFFSET_DATE_TIME.parse(
                "2024-02-29T10:15:30+07:00");
```

This is a snippet inside a method, importing `java.time.format.DateTimeFormatter` and `java.time.temporal.TemporalAccessor`.

From the `parsed` object, you can query:

```java
LocalDate date = parsed.query(TemporalQueries.localDate());
LocalTime time = parsed.query(TemporalQueries.localTime());
ZoneOffset offset = parsed.query(TemporalQueries.offset());
```

**Important regarding zones:**

- `TemporalQueries.offset()` looks for an offset and returns `+07:00`.
- `TemporalQueries.zoneId()` requires an **explicit ZoneId** present in the parsed data; if the input only has an offset without a region zone ID, it typically returns `null`.
- `TemporalQueries.zone()` can return the **offset as a ZoneId** if no region zone ID is present; for the input above, it returns `+07:00`.

Do not treat the string `+07:00` as already providing the history/future rules of a region such as `Asia/Ho_Chi_Minh`. An offset is a fixed shift; a region zone is a set of rules.

### 4.1. `LocalDate.from` and `LocalDateTime.from`

To convert to a concrete type when the input has sufficient information, use a factory:

```java
LocalDate date = LocalDate.from(parsed);
LocalDateTime dateTime = LocalDateTime.from(parsed);
```

This is a snippet inside a method that has variable `parsed`. If the `TemporalAccessor` **lacks sufficient fields** to create the requested object, the `from` method throws `DateTimeException`. For example, `LocalDate.from(MonthDay.of(2,29))` cannot infer a year.

**Do not blindly cast `(LocalDate) parsed`.** `DateTimeFormatter.parse` can return an internal implementation of `TemporalAccessor`; the `from` factory reads the fields to build the right type without assuming the runtime class of the parsed object.

## 5. Complete Example: Parser, TemporalQueries, and Missing Data

Create file **`TemporalParseQueryDemo.java`**:

```java
import java.time.LocalDate;
import java.time.MonthDay;
import java.time.format.DateTimeFormatter;
import java.time.temporal.TemporalAccessor;
import java.time.temporal.TemporalQueries;

public class TemporalParseQueryDemo {
    public static void main(String[] args) {
        TemporalAccessor parsed =
                DateTimeFormatter.ISO_OFFSET_DATE_TIME.parse(
                        "2024-02-29T10:15:30+07:00");

        System.out.println("Parsed date: "
                + parsed.query(TemporalQueries.localDate()));
        System.out.println("Parsed time: "
                + parsed.query(TemporalQueries.localTime()));
        System.out.println("Parsed offset: "
                + parsed.query(TemporalQueries.offset()));
        System.out.println("Parsed zoneId: "
                + parsed.query(TemporalQueries.zoneId()));
        System.out.println("Parsed zone: "
                + parsed.query(TemporalQueries.zone()));
        System.out.println("LocalDate.from: "
                + LocalDate.from(parsed));

        TemporalAccessor partial = MonthDay.of(2, 29);
        System.out.println("MonthDay localDate: "
                + partial.query(TemporalQueries.localDate()));
        System.out.println("MonthDay localTime: "
                + partial.query(TemporalQueries.localTime()));
    }
}
```

Run:

```bash
javac --release 17 TemporalParseQueryDemo.java
java TemporalParseQueryDemo
```

**Stdout:**

```text
Parsed date: 2024-02-29
Parsed time: 10:15:30
Parsed offset: +07:00
Parsed zoneId: null
Parsed zone: +07:00
LocalDate.from: 2024-02-29
MonthDay localDate: null
MonthDay localTime: null
```

The code shows that `TemporalAccessor` is a **general return target of the parser**, not merely a superclass of `LocalDate`. A `localDate` query on a `MonthDay` object cannot guess the year; it returns `null`. If your API does not accept missing information, **validate after parsing** or use a target type with a strict contract.

### 5.1. Using `parse(text, query)` When Target Type Is Known

`DateTimeFormatter` has an overload:

```java
LocalDate parsedDate = DateTimeFormatter.ISO_LOCAL_DATE
        .parse("2024-02-29", LocalDate::from);
```

This is a snippet inside a method. `LocalDate::from` is a `TemporalQuery<LocalDate>` via method reference; parsing and type conversion are combined clearly. When you already know the input is a full ISO date, the simplest approach is still `LocalDate.parse("2024-02-29")`.

## 6. Temporal: The Level Allowing Arithmetic and Adjustments

`Temporal` inherits all reading capabilities of `TemporalAccessor` and adds:

```java
boolean isSupported(TemporalUnit unit);
Temporal with(TemporalField field, long newValue);
Temporal with(TemporalAdjuster adjuster);
Temporal plus(long amount, TemporalUnit unit);
Temporal plus(TemporalAmount amount);
Temporal minus(long amount, TemporalUnit unit);
Temporal minus(TemporalAmount amount);
long until(Temporal endExclusive, TemporalUnit unit);
```

This is an **illustrative API signature listing**; interface overloads may be covariantly implemented by concrete types like `LocalDate`. `Temporal` can operate across multiple time domains, but **this does not mean every Temporal supports every unit or field**.

### 6.1. Two Overloads of `isSupported`

With `Temporal t = LocalDate.of(2024,2,29)`:

```java
boolean hasYear = t.isSupported(ChronoField.YEAR);  // true
boolean addDays = t.isSupported(ChronoUnit.DAYS);  // true
boolean addHours = t.isSupported(ChronoUnit.HOURS); // false
```

This is a snippet inside a method importing `ChronoField` and `ChronoUnit`. `TemporalField` is a **data field** that can be read, such as `YEAR` or `DAY_OF_MONTH`; `TemporalUnit` is an **operation unit**, such as `DAYS` or `HOURS`. When calling generic APIs, verify the overload matching your argument.

`LocalTime` can add hours/minutes but cannot add "a calendar day with year" via `ChronoUnit.DAYS`; `YearMonth` adds months/years but does not support `DAYS`; `Instant` adds appropriate duration units but does not add a calendar month.

### 6.2. `with(field, value)`: Adjusting a Field

`with` creates a new value with one field updated:

```java
LocalDate date = LocalDate.of(2024, 2, 29);
LocalDate firstDay = date.with(
        ChronoField.DAY_OF_MONTH, 1); // 2024-02-01
```

This is a snippet inside a method. `date.with(DAY_OF_MONTH,31)` in February **cannot produce Feb 31**; it throws `DateTimeException` because the direct value of `DAY_OF_MONTH` is outside the current range. Meanwhile, `date.with(MONTH_OF_YEAR,3)` changes the month for the existing date and applies day-clamping rules if needed.

### 6.3. `with(adjuster)`: Applying a Rule

`TemporalAdjusters.lastDayOfMonth()` creates a `TemporalAdjuster`, which can be passed into `with`:

```java
LocalDate date = LocalDate.of(2024, 2, 15);
LocalDate end = date.with(
        TemporalAdjusters.lastDayOfMonth());
// 2024-02-29
```

This is a snippet inside a method. `TemporalAdjusters.next(DayOfWeek.MONDAY)` finds the Monday **after the date under consideration** (excluding today if it is already Monday); `nextOrSame` includes the case where the current date matches. Do not write recurring calendar logic on an object lacking month/day and expect the API to infer it.

### 6.4. `plus/minus`: Amounts and Units

```java
Temporal t = LocalDate.of(2024, 1, 31);

Temporal feb = t.plus(1, ChronoUnit.MONTHS);
Temporal mar = t.plus(2, ChronoUnit.MONTHS);
Temporal chained = feb.plus(1, ChronoUnit.MONTHS);
```

This is a snippet inside a method. `feb` is `2024-02-29`; `mar` is `2024-03-31`; `chained` is `2024-03-29`. **Adding months adjusts for the end of the month**, so adding one month twice can differ from adding two months once. Do not assume an invariant that addition/subtraction always reverses each other exact-to-the-day.

`plus(TemporalAmount)` accepts objects like `Period.ofMonths(1)` or `Duration.ofHours(1)` if the target `Temporal` type supports them. `TemporalAmount` is **another interface**, not a `Temporal`; it describes an amount to add/subtract on a `Temporal`. `Period` uses years/months/days, while `Duration` uses seconds/nanos.

### 6.5. `until`: Computing Difference in a Unit

`t.until(end, ChronoUnit.DAYS)` computes the number of **whole units** from `t` to `end` using the rules of the `Temporal` type. It can be negative if `end` is before `t`.

```java
LocalDate start = LocalDate.of(2024, 1, 31);
LocalDate end = LocalDate.of(2024, 2, 29);
long days = start.until(end, ChronoUnit.DAYS); // 29
```

This is a snippet inside a method. `ChronoUnit.DAYS.between(start, end)` can also express this request. If you want the result in **calendar years/months/days**, use `Period.between(start, end)`; if you want **elapsed seconds** between two events, use `Duration.between(startInstant, endInstant)`.

**Note:** `until(end, unit)` returns the **number of whole units** in the requested unit; when the unit is `MONTHS`, it does not mean "round up to one month if there are a few extra days".

## 7. Java 17+ Program: Temporal.plus, with, and until

Create file **`TemporalMutationDemo.java`**:

```java
import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.temporal.ChronoField;
import java.time.temporal.ChronoUnit;
import java.time.temporal.Temporal;
import java.time.temporal.TemporalAdjusters;

public class TemporalMutationDemo {
    public static void main(String[] args) {
        Temporal base = LocalDate.of(2024, 1, 31);
        Temporal feb = base.plus(1, ChronoUnit.MONTHS);

        System.out.println("Base: " + base);
        System.out.println("Plus one month: " + feb);
        System.out.println("Plus two months: "
                + base.plus(2, ChronoUnit.MONTHS));
        System.out.println("Chained: "
                + feb.plus(1, ChronoUnit.MONTHS));
        System.out.println("With day 1: "
                + base.with(ChronoField.DAY_OF_MONTH, 1));
        System.out.println("February last day: "
                + feb.with(TemporalAdjusters.lastDayOfMonth()));
        System.out.println("Days until leap day: "
                + base.until(LocalDate.of(2024, 2, 29),
                        ChronoUnit.DAYS));

        System.out.println("Date supports DAYS: "
                + base.isSupported(ChronoUnit.DAYS));
        System.out.println("Date supports HOURS: "
                + base.isSupported(ChronoUnit.HOURS));

        Temporal ym = YearMonth.of(2024, 2);
        System.out.println("YearMonth + MONTHS: "
                + ym.plus(1, ChronoUnit.MONTHS));
        System.out.println("YearMonth supports DAYS: "
                + ym.isSupported(ChronoUnit.DAYS));

        boolean hoursRejected = false;
        try {
            base.plus(1, ChronoUnit.HOURS);
        } catch (DateTimeException ex) {
            hoursRejected = true;
        }
        System.out.println("Date HOURS rejected: "
                + hoursRejected);
    }
}
```

Run:

```bash
javac --release 17 TemporalMutationDemo.java
java TemporalMutationDemo
```

**Stdout:**

```text
Base: 2024-01-31
Plus one month: 2024-02-29
Plus two months: 2024-03-31
Chained: 2024-03-29
With day 1: 2024-01-01
February last day: 2024-02-29
Days until leap day: 29
Date supports DAYS: true
Date supports HOURS: false
YearMonth + MONTHS: 2024-03
YearMonth supports DAYS: false
Date HOURS rejected: true
```

**Explanation:** The `Temporal` interface lets you call the same family of methods on `LocalDate` and `YearMonth`, yet the set of supported `ChronoUnit` values **differs**. `LocalDate` does not support adding hours because it has no time-of-day; `YearMonth` does not support `DAYS` because it contains no day. The `base` value does not change, matching the new-result semantics of standard date-time types.

## 8. The java.time.temporal Ecosystem: Distinct Roles of the Interfaces

The interface names look similar and are easily confused. The following table separates them by **interaction dimension**:

| Interface | What question does it answer? | Example |
| --- | --- | --- |
| `TemporalAccessor` | "Which fields can be read and what are their values?" | `date.getLong(EPOCH_DAY)` |
| `Temporal` | "Can an adjusted copy of this date-time be computed?" | `date.plus(1, DAYS)` |
| `TemporalField` | "How is a date-time field defined/read/set?" | `ChronoField.DAY_OF_MONTH` |
| `TemporalUnit` | "How is a time unit added/subtracted/measured?" | `ChronoUnit.MONTHS` |
| `TemporalQuery<R>` | "Extract or compute information of type R from a TemporalAccessor?" | `TemporalQueries.localDate()` |
| `TemporalAdjuster` | "Apply an adjustment rule to a Temporal?" | `TemporalAdjusters.lastDayOfMonth()` |
| `TemporalAmount` | "Total amount of time to add/subtract on a Temporal?" | `Period.ofMonths(2)`, `Duration.ofHours(3)` |

### 8.1. TemporalField and ChronoField

`ChronoField` is an **enum implementing TemporalField**, describing common fields:

- `YEAR`, `YEAR_OF_ERA`, `MONTH_OF_YEAR`, `DAY_OF_MONTH`, `DAY_OF_WEEK`.
- `HOUR_OF_DAY`, `MINUTE_OF_HOUR`, `SECOND_OF_MINUTE`, `NANO_OF_SECOND`.
- `EPOCH_DAY`, `INSTANT_SECONDS`, `OFFSET_SECONDS`.

Not all types support the same fields. `Instant` supports `INSTANT_SECONDS` but cannot directly read `MONTH_OF_YEAR` in local time without providing a zone. `LocalDate` supports `EPOCH_DAY` but does not have `INSTANT_SECONDS` because a calendar date has not specified a time of day or time zone.

`TemporalField` also defines behaviors such as `isSupportedBy(temporal)`, `rangeRefinedBy(temporal)`, `getFrom(temporal)`, and `adjustInto(temporal,newValue)`. In normal application code, it is usually **more readable** to call `temporal.isSupported(field)`, `temporal.getLong(field)`, and `temporal.with(field,value)`.

### 8.2. TemporalUnit and ChronoUnit

`ChronoUnit` is an **enum implementing TemporalUnit**: `NANOS`, `MICROS`, `MILLIS`, `SECONDS`, `MINUTES`, `HOURS`, `HALF_DAYS`, `DAYS`, `WEEKS`, `MONTHS`, `YEARS`, `DECADES`, `CENTURIES`, `MILLENNIA`, `ERAS`, `FOREVER`.

Some units are **estimated** in terms of physical duration. For example, `MONTHS`/`YEARS` do not have a fixed number of seconds, and `DAYS` across a seasonal time change can be 23 or 25 actual hours. `ChronoUnit.DAYS.getDuration()` returns 24 hours in the sense of the **standard estimated duration of the unit**, not proof that every calendar day in every zone has exactly 86,400 seconds.

`TemporalUnit` has methods such as `isSupportedBy(Temporal)`, `addTo(Temporal,long)`, and `between(Temporal,Temporal)`. Business code is usually clearer using `temporal.plus(n, unit)` and `start.until(end, unit)`.

### 8.3. TemporalAdjuster vs TemporalAmount

- `TemporalAdjuster` is a **rule-based transformation function**: "last day of month", "next Monday", "working day according to a custom calendar". The interface has `adjustInto(Temporal)`, usually used with `temporal.with(adjuster)`.
- `TemporalAmount` is an **amount** of time: "2 months + 3 days", "90 minutes". The interface has `addTo(Temporal)`, `subtractFrom(Temporal)`, `get(TemporalUnit)`, and `getUnits()`.

Example of two different intents:

```java
LocalDate date = LocalDate.of(2024, 2, 15);
LocalDate endOfMonth = date.with(
        TemporalAdjusters.lastDayOfMonth()); // 2024-02-29
LocalDate oneMonthLater = date.plus(
        Period.ofMonths(1)); // 2024-03-15
```

This is a snippet inside a method. `lastDayOfMonth()` is an **adjustment rule**, whereas `Period.ofMonths(1)` is a **calendar amount**. Using the right concept prevents generic code from becoming confusing.

## 9. Custom TemporalQuery: Readable Without Requiring Full Information

If a function only needs to query data, accept `TemporalAccessor` and do not require the object to support addition/subtraction.

For example, a query that outputs an ISO year–month if both fields are present:

```java
TemporalQuery<String> yearMonthLabel = temporal -> {
    if (!temporal.isSupported(ChronoField.YEAR)
            || !temporal.isSupported(ChronoField.MONTH_OF_YEAR)) {
        return "n/a";
    }
    return String.format(
            Locale.ROOT, "%04d-%02d",
            temporal.get(ChronoField.YEAR),
            temporal.get(ChronoField.MONTH_OF_YEAR));
};
```

This is a snippet inside a method, importing `java.time.temporal.TemporalQuery`, `ChronoField`, and `java.util.Locale`. `TemporalQuery<R>` is a **functional interface**, so it can be implemented with a lambda; it **must not assume** every `TemporalAccessor` has both `YEAR` and `MONTH_OF_YEAR`.

Applying it:

```java
String first = LocalDate.of(2024, 2, 29)
        .query(yearMonthLabel); // "2024-02"

String unknown = MonthDay.of(2, 29)
        .query(yearMonthLabel); // "n/a"
```

This is a snippet inside a method; `MonthDay` has no `YEAR`. This pattern explicitly returns `"n/a"`; standard `TemporalQueries` may return `null`. When designing a public API, decide clearly whether missing information produces **null, Optional, a sentinel, or an exception**, rather than switching inconsistently across call sites.

### 9.1. What Can a Custom TemporalQuery Do?

A `TemporalQuery<R>` can read multiple `TemporalField` values from a `TemporalAccessor` and compute a result `R`, for example:

- Extract year–month or a reporting code from a date.
- Choose an appropriate formatting rule when fields exist.
- Check whether `YEAR`/`MONTH`/`DAY` are all present to compute a date.
- Extract precision or offset when parsing data.
- Detect a valid state of a partial input model.

**Do not** turn a query into a hidden way to mutate another object. Queries belong to the **read dimension**, while adjustments belong to `Temporal`/`TemporalAdjuster`.

## 10. Complete Program: TemporalQuery, TemporalField, and OptionalInt

Create file **`TemporalQueryDemo.java`**:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.MonthDay;
import java.time.temporal.ChronoField;
import java.time.temporal.TemporalAccessor;
import java.time.temporal.TemporalField;
import java.time.temporal.TemporalQuery;
import java.util.Locale;
import java.util.OptionalInt;

public class TemporalQueryDemo {
    static OptionalInt readMonth(TemporalAccessor value) {
        TemporalField field = ChronoField.MONTH_OF_YEAR;

        if (!value.isSupported(field)) {
            return OptionalInt.empty();
        }
        return OptionalInt.of(value.get(field));
    }

    public static void main(String[] args) {
        TemporalQuery<String> yearMonthLabel = temporal -> {
            if (!temporal.isSupported(ChronoField.YEAR)
                    || !temporal.isSupported(
                            ChronoField.MONTH_OF_YEAR)) {
                return "n/a";
            }
            return String.format(
                    Locale.ROOT, "%04d-%02d",
                    temporal.get(ChronoField.YEAR),
                    temporal.get(ChronoField.MONTH_OF_YEAR));
        };

        LocalDate date = LocalDate.of(2024, 2, 29);
        MonthDay partial = MonthDay.of(2, 29);
        Instant instant =
                Instant.parse("2024-02-29T00:00:00Z");

        System.out.println("Date label: "
                + date.query(yearMonthLabel));
        System.out.println("MonthDay label: "
                + partial.query(yearMonthLabel));
        System.out.println("Date month: "
                + readMonth(date));
        System.out.println("MonthDay month: "
                + readMonth(partial));
        System.out.println("Instant month: "
                + readMonth(instant));
    }
}
```

Run:

```bash
javac --release 17 TemporalQueryDemo.java
java TemporalQueryDemo
```

**Stdout:**

```text
Date label: 2024-02
MonthDay label: n/a
Date month: OptionalInt[2]
MonthDay month: OptionalInt[2]
Instant month: OptionalInt.empty
```

Both `readMonth` and the query **require only `TemporalAccessor`** because they perform no addition/subtraction. An `Instant` has no local month, so it returns `OptionalInt.empty`; to know the month at a specific location, first call `instant.atZone(zone)`.

**Choosing `OptionalInt`:** When a field might not exist, `OptionalInt.empty()` avoids confusing "no month" with a number like 0. However, do not wrap every field in `Optional` if the model already guarantees the field is supported; using the concrete type `LocalDate` and `getMonthValue()` is simpler.

## 11. Generic API Design: Choosing TemporalAccessor or Temporal?

### 11.1. Read-Only Functions Should Accept TemporalAccessor

```java
static boolean hasDate(TemporalAccessor value) {
    return value.isSupported(ChronoField.YEAR)
            && value.isSupported(ChronoField.MONTH_OF_YEAR)
            && value.isSupported(ChronoField.DAY_OF_MONTH);
}
```

This is a **method declaration snippet inside a class**, not a standalone file. With `LocalDate` it typically returns true; with `MonthDay` or `LocalTime` it returns false. **This does not mean** the presence of those three fields automatically validates every combination of values if a custom implementation breaks the contract; when you need a real ISO date, convert with `LocalDate.from(value)` and handle the exception.

### 11.2. Functions Performing Arithmetic Need Temporal

```java
static Temporal shift(
        Temporal input, long amount, TemporalUnit unit) {
    if (!input.isSupported(unit)) {
        throw new IllegalArgumentException(
                "unsupported unit: " + unit);
    }
    return input.plus(amount, unit);
}
```

This is a **method inside a class**, importing `Temporal` and `TemporalUnit`. It can accept `LocalDate` adding `DAYS` or `LocalTime` adding `MINUTES`; however, `LocalDate` adding `HOURS` is invalid.

**If the method accepted `TemporalAccessor`**, the call `input.plus(...)` would not compile because that interface does not declare `plus`. Do not blindly cast every `TemporalAccessor` variable to `Temporal` without checking. A `MonthDay` can read month/day but is not a `Temporal`; casting it to `Temporal` will cause `ClassCastException`.

### 11.3. Returning the Right Type

`Temporal.plus` at the interface level returns `Temporal`, so the generic `shift` function above also returns `Temporal`. Implementations like `LocalDate.plus(...)` typically have a **covariant concrete return type** like `LocalDate`, allowing clearer code when you know the data type.

If an application API **only accepts dates**, it is usually better to write:

```java
static LocalDate addDays(LocalDate date, long days) {
    return date.plusDays(days);
}
```

This is an illustrative method. **Do not force-generalize** every operation just to accept `Temporal` if the domain clearly works only with `LocalDate`. Generic design is useful when multiple date-time types genuinely share an input contract and set of supported fields/units.

### 11.4. Preserving Calendar / Elapsed Semantics

`Temporal` is a general interface and does not make domain decisions for you. `ChronoUnit.DAYS` on `ZonedDateTime` follows local calendar date arithmetic, whereas `ChronoUnit.HOURS` means elapsed duration on the real timeline across DST. Similarly, `Period.ofDays(1)` and `Duration.ofDays(1)` can differ when applied to a `ZonedDateTime` across a time shift.

If code needs to compute seconds elapsed between two events, choose `Instant` or two `ZonedDateTime.toInstant()` values and use `Duration.between(...)`. If you need to increment months on a billing schedule, use `LocalDate.plusMonths` or `YearMonth.plusMonths` according to the chosen end-of-month rule.

## 12. Temporal and Adjustments: Edge Cases to Understand

### 12.1. Not All `with` Operations Behave the Same

`LocalDate.of(2024,1,31).with(ChronoField.MONTH_OF_YEAR,2)` can adjust the day to remain valid in the new month, yielding `2024-02-29`. However, `LocalDate.of(2024,2,29).with(ChronoField.DAY_OF_MONTH,31)` requests **February 31**, outside the current range, so it throws `DateTimeException`. Do not assume the same "auto-clamp" behavior for every field.

### 12.2. Adding One Month Repeatedly May Not Be Associative

`LocalDate.of(2024,1,31).plusMonths(1).plusMonths(1)` → **2024-03-29**, whereas `plusMonths(2)` → **2024-03-31**. When building an "always end of month" schedule, use `YearMonth.plusMonths(i).atEndOfMonth()` from the original month instead of chaining additions on an already-clamped date.

### 12.3. A Temporal May Not Contain a Zone

`LocalDateTime` implements `Temporal` but **contains no ZoneId or offset**. A local date-time in a zone with a DST gap/overlap can correspond to 0 or 2 instants. `LocalDateTime.atZone(zone)` must resolve according to zone rules; it is not a data-neutral setter.

### 12.4. Instant Does Not Inherently Have a Regional Date/Month

`Instant.parse("2024-02-29T00:00:00Z").get(ChronoField.MONTH_OF_YEAR)` is invalid. To get the month of this instant in a region:

```java
Instant instant =
        Instant.parse("2024-02-29T00:00:00Z");

int month = instant.atZone(
        ZoneId.of("Asia/Ho_Chi_Minh"))
        .getMonthValue(); // 2
```

This is a snippet inside a method. One instant in two different regions can fall on two different local **days/months** near midnight.

### 12.5. Interfaces Do Not Replace Validation

Even when `temporal.isSupported(field)` returns true, an operation can still fail if:

- The field is only safe via `getLong`, not `get`.
- `with(field, value)` receives a value outside `range(field)`.
- The unit is unsupported, or arithmetic overflows the bounds of the date-time type.
- A parser result lacks enough fields to convert to `LocalDate`, `LocalDateTime`, or `ZonedDateTime`.
- A zone/local time falls in a gap or overlap, requiring a policy choice.
- Null object: reference interfaces do not prevent null when a variable holds missing data.

Test these cases using **exact exception types** and specific expectations, rather than assuming method calls always succeed whenever field names are present.

## 13. Clock in the "Temporal and Clock" Group: A Separate Role

`java.time.Clock` is a **source providing "now"** with a zone; `Clock` itself **does not implement `TemporalAccessor` or `Temporal`**. It is not a date-time with field `YEAR` or method `plus(DAYS)`. `Instant.now(clock)`, `LocalDate.now(clock)`, `LocalDateTime.now(clock)`, and `ZonedDateTime.now(clock)` use the same clock but return different **date-time types**.

Example of a fixed clock:

```java
Clock fixed = Clock.fixed(
        Instant.parse("2024-02-28T23:30:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"));
```

This is a snippet inside a method. At `23:30` UTC on `2024-02-28`, the local time in `Asia/Ho_Chi_Minh` is **06:30 on 2024-02-29**.

**Value in testing:** Inject `Clock` into services instead of calling `LocalDate.now()`/`Instant.now()` arbitrarily in multiple places. This lets you write deterministic, reproducible unit tests that do not depend on the current wall-clock date.

### 13.1. Java 17+ Demo: Clock Is Not a Temporal

Create file **`TemporalClockDemo.java`**:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class TemporalClockDemo {
    public static void main(String[] args) {
        Clock fixed = Clock.fixed(
                Instant.parse("2024-02-28T23:30:00Z"),
                ZoneId.of("Asia/Ho_Chi_Minh"));

        System.out.println("Clock zone: " + fixed.getZone());
        System.out.println("Clock instant: " + Instant.now(fixed));
        System.out.println("Clock date: " + LocalDate.now(fixed));
        System.out.println("Clock time: " + LocalTime.now(fixed));
        System.out.println("Clock dateTime: "
                + LocalDateTime.now(fixed));
        System.out.println("Clock zoned: "
                + ZonedDateTime.now(fixed));
    }
}
```

Compile and run:

```bash
javac --release 17 TemporalClockDemo.java
java TemporalClockDemo
```

**Stdout:**

```text
Clock zone: Asia/Ho_Chi_Minh
Clock instant: 2024-02-28T23:30:00Z
Clock date: 2024-02-29
Clock time: 06:30
Clock dateTime: 2024-02-29T06:30
Clock zoned: 2024-02-29T06:30+07:00[Asia/Ho_Chi_Minh]
```

**Reading the output:** The clock provides the instant `23:30Z` and region zone; `Instant.now` returns the UTC instant, `LocalDate.now` computes the date in that zone, `LocalDateTime.now` holds the local date–time without retaining the zone, and `ZonedDateTime.now` retains the region and resolved offset. `Clock` is not a general interface for reading `YEAR` or adding `DAYS`.

`Clock.systemDefaultZone()` and `LocalDate.now()` are valid when a product **intentionally** uses the default zone, but in unit tests wanting reproducible results, prefer `Clock.fixed` and an explicit zone.

## 14. Overview of Exceptions and Type Safety

A group of common errors:

| Situation | Result / Handling |
| --- | --- |
| `LocalTime.get(DAY_OF_MONTH)` | `UnsupportedTemporalTypeException` |
| `LocalDate.plus(1, HOURS)` | `UnsupportedTemporalTypeException` |
| `LocalDate.get(EPOCH_DAY)` | `DateTimeException` because field cannot be fetched as `int`; use `getLong` |
| `Instant.get(INSTANT_SECONDS)` | `DateTimeException`; use `getLong` |
| `LocalDate.of(2023,2,29)` | `DateTimeException` because date is invalid |
| `LocalDate.from(MonthDay.of(2,29))` | `DateTimeException` because year is missing |
| `(Temporal) MonthDay.of(2,29)` | Invalid; if cast from `TemporalAccessor` at runtime, `ClassCastException` |
| `Temporal.with(DAY_OF_MONTH, 31)` in February | `DateTimeException` |
| Adding past `LocalDate.MAX` | May throw `DateTimeException` |
| Passing `null` to a method that does not accept null | Usually `NullPointerException` |
| `TemporalQueries.localDate()` on value missing a date | May return `null`, does not necessarily throw |

`UnsupportedTemporalTypeException` **extends `DateTimeException`**. In an application, use sufficiently specific errors so callers know whether the input is invalid, a field is missing, or a conversion is impossible. Avoid `catch (Exception)` silently returning a default date: this easily hides data bugs.

### 14.1. Do Not Cast from a Read-Only Interface

The following snippet is an **anti-pattern**, not production code:

```java
TemporalAccessor input = MonthDay.of(2, 29);
Temporal wrong = (Temporal) input; // ClassCastException at runtime
```

The compiler permits the cast on a `TemporalAccessor` variable because this interface can point to many implementations, yet at runtime `MonthDay` **does not implement Temporal**. If you need date–month arithmetic, obtain the year from the **business source** and build a `LocalDate`/`YearMonth` before adding/subtracting.

### 14.2. An Exception Does Not Always Mean a Field Is Missing

When `isSupported(field) == true` but `get(field)` throws because of the `int` range, switch to `getLong`. If `isSupported(field) == false`, do not try `getLong` hoping Java will infer it. These two cases differ:

- **Field is unsupported** by the temporal: missing information or outside that type's domain.
- **Field is supported but cannot be represented as int**: use `getLong` per the contract.

Tests should include **at least one example of each case**.

## 15. Testing Checklist for TemporalAccessor/Temporal

| Case | Required check |
| --- | --- |
| `LocalDate` has `YEAR/MONTH/DAY` | `isSupported == true`; `get` succeeds |
| `LocalDate` has no hour | `isSupported(HOUR_OF_DAY) == false` |
| `LocalTime` has no date | `isSupported(DAY_OF_MONTH) == false` |
| `MonthDay` holds only month/day | No `YEAR`, not a `Temporal` |
| `Instant` holds instant fields only | `getLong(INSTANT_SECONDS)` |
| `EPOCH_DAY` | `isSupported == true`, but `get` is unsuitable; use `getLong` |
| `range(DAY_OF_MONTH)` leap year | Feb 2024: 1–29 |
| `range(DAY_OF_MONTH)` common year | Feb 2023: 1–28 |
| `query(localDate)` from complete formatter result | Returns valid `LocalDate` |
| `query(localDate)` from `MonthDay` | Returns `null` |
| `query(zoneId)` from offset-only text | Returns `null` |
| `query(zone)` from offset-only text | Returns offset as `ZoneId` |
| `Temporal.isSupported(DAYS)` on `LocalDate` | `true` |
| `Temporal.isSupported(HOURS)` on `LocalDate` | `false`, `plus` `HOURS` rejected |
| `Temporal.isSupported(MONTHS)` on `YearMonth` | `true` |
| `Temporal.isSupported(DAYS)` on `YearMonth` | `false` |
| `with(field,value)` valid/invalid day-of-month | Adjusts or throws depending on field |
| `plus(MONTHS)` at end of month | Do not assume multi-step addition equals single-step |
| `until(...,DAYS)` on `LocalDate` | Whole day count is accurate |
| Custom `TemporalQuery` when field is missing | Does not read missing field |
| `Clock.fixed` and zone | Reproducible output, independent of run date |
| DST date, gap/overlap | Distinguish `Period`/`Duration` and region/offset |

If a generic API is used by multiple time classes, **test every supported class**. A method that only works with `LocalDate` yet is declared to accept any `Temporal` can fail when called with `YearMonth`, `LocalTime`, or `Instant` if there are no guards.

## 16. Java 17+: Automated Contract Tests for the Interfaces

Create file **`TemporalBoundaryChecks.java`**. The program does not rely on the `-ea` flag because it uses `check` to explicitly throw `AssertionError` when a discrepancy is detected:

```java
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.MonthDay;
import java.time.YearMonth;
import java.time.temporal.ChronoField;
import java.time.temporal.ChronoUnit;
import java.time.temporal.Temporal;
import java.time.temporal.TemporalAccessor;
import java.time.temporal.TemporalQueries;

public class TemporalBoundaryChecks {
    static void check(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        TemporalAccessor date = LocalDate.of(2024, 2, 29);
        TemporalAccessor time = LocalTime.of(9, 30);
        TemporalAccessor partial = MonthDay.of(2, 29);

        check(date.isSupported(ChronoField.YEAR),
                "date must support YEAR");
        check(!date.isSupported(ChronoField.HOUR_OF_DAY),
                "date must not support HOUR");
        check(!time.isSupported(ChronoField.DAY_OF_MONTH),
                "time must not support DAY_OF_MONTH");
        check(!partial.isSupported(ChronoField.YEAR),
                "MonthDay must not support YEAR");
        check(!(partial instanceof Temporal),
                "MonthDay must not implement Temporal");
        System.out.println("Field support: PASS");

        check(date.getLong(ChronoField.EPOCH_DAY) == 19782,
                "wrong epoch day");
        boolean intRejected = false;
        try {
            date.get(ChronoField.EPOCH_DAY);
        } catch (DateTimeException ex) {
            intRejected = true;
        }
        check(intRejected, "get(EPOCH_DAY) should fail");
        System.out.println("getLong: PASS");

        check(date.range(ChronoField.DAY_OF_MONTH)
                .getMaximum() == 29,
                "wrong leap month range");
        check(LocalDate.of(2023, 2, 15)
                .range(ChronoField.DAY_OF_MONTH)
                .getMaximum() == 28,
                "wrong common month range");
        System.out.println("ValueRange: PASS");

        check(partial.query(TemporalQueries.localDate()) == null,
                "partial unexpectedly has LocalDate");
        check(date.query(TemporalQueries.localDate())
                .equals(LocalDate.of(2024, 2, 29)),
                "wrong local date query");
        System.out.println("Queries: PASS");

        Temporal base = LocalDate.of(2024, 1, 31);
        check(base.isSupported(ChronoUnit.DAYS),
                "LocalDate must support DAYS");
        check(!base.isSupported(ChronoUnit.HOURS),
                "LocalDate must not support HOURS");
        check(base.plus(1, ChronoUnit.MONTHS)
                .equals(LocalDate.of(2024, 2, 29)),
                "wrong month adjustment");
        check(base.until(LocalDate.of(2024, 2, 29),
                ChronoUnit.DAYS) == 29,
                "wrong day difference");
        System.out.println("Temporal arithmetic: PASS");

        Temporal ym = YearMonth.of(2024, 2);
        check(ym.isSupported(ChronoUnit.MONTHS)
                && !ym.isSupported(ChronoUnit.DAYS),
                "wrong YearMonth units");
        check(ym.plus(1, ChronoUnit.MONTHS)
                .equals(YearMonth.of(2024, 3)),
                "wrong YearMonth shift");
        System.out.println("YearMonth: PASS");

        Instant instant =
                Instant.parse("2024-02-29T00:00:00Z");
        check(instant.getLong(ChronoField.INSTANT_SECONDS)
                == 1709164800L,
                "wrong epoch seconds");
        check(!instant.isSupported(ChronoField.MONTH_OF_YEAR),
                "Instant has no local month");
        System.out.println("Instant: PASS");
        System.out.println("All checks: PASS");
    }
}
```

Run:

```bash
javac --release 17 TemporalBoundaryChecks.java
java TemporalBoundaryChecks
```

**Stdout:**

```text
Field support: PASS
getLong: PASS
ValueRange: PASS
Queries: PASS
Temporal arithmetic: PASS
YearMonth: PASS
Instant: PASS
All checks: PASS
```

**Why are these tests necessary?** They distinguish field support from unit support, catch places where `getLong` is required instead of `get`, verify February day bounds for leap and common years, confirm `TemporalQuery` can return null, confirm `YearMonth` has no `DAYS`, and prevent errors from reading a local month directly from an `Instant`. The assertions use fixed data and do not depend on a real clock.

## 17. Common Mistakes When Learning TemporalAccessor/Temporal

1. **Thinking `TemporalAccessor` can call `plus`:** it is a read-only interface; only `Temporal` has these arithmetic methods.
2. **Thinking every `TemporalAccessor` is also a `Temporal`:** `MonthDay`, `Month`, and `DayOfWeek` are counterexamples.
3. **Thinking `Temporal` is a concrete class:** it is an **interface**, whereas `LocalDate`/`Instant`/`YearMonth` are implementations with different structures.
4. **Thinking "read-write" in the docs means the source object is mutated:** standard operations produce adjusted values; assign the new result variable.
5. **Confusing `TemporalField` with `TemporalUnit`:** `YEAR` is a field, `YEARS` is a unit.
6. **Confusing the two overloads of `isSupported`:** a field supported for reading differs from a unit supported for addition/subtraction.
7. **Calling `get` for `EPOCH_DAY` or `INSTANT_SECONDS`:** even though the field is supported, its range exceeds `int`; use `getLong`.
8. **Calling `getLong` on an unsupported field expecting it to be inferred:** missing information still fails.
9. **Reading `MONTH_OF_YEAR` directly from `Instant`:** lacks a zone, so it has no local month.
10. **Reading `YEAR` directly from `LocalTime`:** holds only time-of-day, no date/year.
11. **Using `MonthDay` and expecting generic month addition:** lacks a year to verify leap February.
12. **Casting `(LocalDate) formatter.parse(...)`:** the parse result is a `TemporalAccessor`, not guaranteed to be a `LocalDate`; use `LocalDate.from` or parse with a query.
13. **Thinking `TemporalQueries.zoneId()` equals `offset()`:** data with only an offset contains no geographic region.
14. **Calling `TemporalQueries.localDate()` on `MonthDay`-only data without handling null:** lacks a year.
15. **Using a fixed `range(DAY_OF_MONTH)` of 1–31 for every month:** February has 28/29 days; use `range` on the specific temporal.
16. **Assuming every `Temporal` supports `DAYS`:** `YearMonth` supports `MONTHS` but not `DAYS`.
17. **Using `LocalDate.plus(1,HOURS)`:** `LocalDate` has no hours.
18. **Using `with(DAY_OF_MONTH,31)` on February expecting Java to clamp to the last day:** invalid field updates fail.
19. **Assuming adding one month then adding one more month always equals adding two months directly:** differs on Jan 31.
20. **Mixing `Period` and `Duration`:** calendar days/months do not equate to absolute seconds.
21. **Using `until(...,MONTHS)` thinking it rounds up partial months:** the API counts whole units according to the type's semantics.
22. **Applying a `TemporalAdjuster` to any `Temporal` without checking supported fields:** "last day of month" is unsuitable for `LocalTime`.
23. **Using `Clock` as a `Temporal` to read `YEAR` or add `DAYS`:** `Clock` is a source for `now`/zone, not a date-time value.
24. **Using `LocalDate.now()` in tests expecting fixed output:** inject `Clock.fixed` instead.
25. **Treating `ZoneOffset` and region `ZoneId` as identical:** a fixed offset does not carry a country's future rules.
26. **Ignoring `DateTimeException`/`UnsupportedTemporalTypeException`:** unsupported fields/units are a contract issue, not just bad input.
27. **Assuming all date-times have the same scheduling capabilities:** `LocalDate`, `YearMonth`, `LocalTime`, and `Instant` carry different information.
28. **Writing a function accepting `Temporal` just to handle a single `LocalDate`:** can make code harder to read with no generic benefit.
29. **Writing queries that depend on side effects:** queries should read and return a result, not mutate external state.
30. **Testing only normal dates:** also test missing fields, leap years, month-ends, unsupported units, and incomplete parser data.

## 18. Self-Check Questions

1. How do `TemporalAccessor` and `Temporal` differ in capability?
2. Does `Temporal extends TemporalAccessor` or the other way around?
3. Is `MonthDay.of(2,29)` a `Temporal`? Why?
4. When `date.isSupported(EPOCH_DAY)` is true, can you call `date.get(EPOCH_DAY)`?
5. What is the difference between `TemporalField.YEAR` and `TemporalUnit.YEARS`? How must the standard constants actually be written?
6. What does `LocalDate.isSupported(ChronoUnit.HOURS)` return and why?
7. `YearMonth` supports adding `MONTHS`, does it support `DAYS`?
8. What type does `DateTimeFormatter.parse` return? Should you cast it directly to `LocalDate`?
9. Is `TemporalQueries.zoneId()` necessarily the same as `TemporalQueries.zone()` when the string only has `+07:00`?
10. When parsing input missing `YEAR`, what can `TemporalQueries.localDate()` return?
11. How does `Temporal.plus(TemporalAmount)` differ in intent from `Temporal.with(TemporalAdjuster)`?
12. What date is `LocalDate.of(2024,1,31).plusMonths(1).plusMonths(1)`? What about `plusMonths(2)`?
13. Does `Instant` know the month in local time before choosing a zone?
14. Why is `Clock.fixed` useful in unit tests?
15. When only `LocalDate` is truly needed, should every method be forced to accept a generic `Temporal`?
16. Does `Temporal.until(end,DAYS)` automatically return a year–month–day `Period`?

**Answer hints:** (1) Accessor reads; Temporal adds `with`/`plus`/`minus`/`until` and unit support. (2) `Temporal extends TemporalAccessor`. (3) No; it lacks a year for complete generic addition. (4) No; `EPOCH_DAY` requires `getLong`. (5) A field is a property to read/set, a unit is a unit for addition/subtraction; use `ChronoField.YEAR` and `ChronoUnit.YEARS`—there are no constants `TemporalField.YEAR` or `TemporalUnit.YEARS`. (6) `false` because `LocalDate` has no time-of-day. (7) No. (8) `TemporalAccessor`; use `LocalDate.from` or parse with a query. (9) No; `zoneId` may be `null` while `zone` is the `ZoneOffset`. (10) `null`. (11) Adding a time amount versus applying an adjustment rule. (12) `2024-03-29` and `2024-03-31`. (13) No; you must call `atZone(zone)`. (14) Keeps `Instant` and zone fixed. (15) No; use `LocalDate` if the domain only has dates. (16) No; it returns a `long` count of whole days; `Period.between` is a separate API.

**Conclusion:** `TemporalAccessor` and `Temporal` are **two levels of contract**, not two date-time classes. `TemporalAccessor` lets you read fields, ranges, and queries even from partial representations like `MonthDay` or formatter results; `Temporal` applies addition/subtraction, adjustments, and unit counting to types with sufficient information like `LocalDate`, `YearMonth`, and `Instant`. When designing APIs, pick the **minimal interface matching the operation**, check both field and unit support, use `getLong` where appropriate, understand that queries can return `null`, preserve calendar/zone semantics, and use a separate `Clock` to obtain the current time. This keeps date–time logic clear, type-safe, and easy to test in modern Java.

## Official Java SE Documentation — Current APIs

- `TemporalAccessor` — `isSupported(field)`, `range`, `get/getLong`, and `query`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/TemporalAccessor.html
- `Temporal` — `extends TemporalAccessor`, `isSupported(unit)`, `with`, `plus`, `minus`, `until`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/Temporal.html
- `TemporalField` and `ChronoField` — field definitions and standard constants: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/TemporalField.html and https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/ChronoField.html
- `TemporalUnit` and `ChronoUnit` — units for addition/subtraction and calculating differences: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/TemporalUnit.html and https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/ChronoUnit.html
- `TemporalQuery` / `TemporalQueries` — querying temporal values: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/TemporalQuery.html and https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/TemporalQueries.html
- `TemporalAdjuster` / `TemporalAdjusters` — rule-based adjustments: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/TemporalAdjuster.html and https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/TemporalAdjusters.html
- `TemporalAmount` / `Period` / `Duration` — calendar periods and durations: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/TemporalAmount.html and https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Period.html
- `MonthDay` — `TemporalAccessor` that is not a `Temporal`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/MonthDay.html
- `LocalDate`, `YearMonth`, `Instant` — concrete temporal types: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalDate.html and https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html
- `Clock` — source providing `now` and zone for testing: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html

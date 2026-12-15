# TemporalQuery, TemporalQueries, and Custom Queries in Java

> **Module:** Java 8 — Temporal and Clock. Main topic: how to **query a temporal object to extract information** using `TemporalAccessor.query(TemporalQuery<R>)`, the built-in queries in `TemporalQueries`, and how to write custom `TemporalQuery` implementations for business rules. All core APIs in this lesson date back to Java 8 and remain in use in modern JDKs.

## 1. What Problem Does TemporalQuery Solve?

In `java.time`, each date-time type holds different information:

- `LocalDate` knows **year, month, day**, but has no time or time zone.
- `LocalTime` knows **hour, minute, second**, but has no date.
- `LocalDateTime` has local date and time, yet **has no offset/zone**.
- `OffsetDateTime` has date/time with a **UTC offset** such as `+07:00`.
- `ZonedDateTime` has date/time attached to a `ZoneId` with regional time-zone rules.
- `Instant` has a point on the timeline, yet itself holds neither a **local date** nor a **time zone**.

So when writing a function that accepts a general temporal value, how do you ask:

- Does this value have a local date?
- Does it have a local time?
- Does it have a real `ZoneId` or only a `ZoneOffset`?
- Which calendar system does this value use?
- What is the smallest unit supported by this data type?
- According to application rules, is this a weekend date?
- What date is the next Monday?

That is the role of **`TemporalQuery<R>`**: encapsulating logic to **extract or derive a piece of information** from a `TemporalAccessor` and return a result of type `R`.

First example:

~~~java
LocalDateTime value = LocalDateTime.of(2025, 7, 5, 9, 30);

LocalDate date = value.query(TemporalQueries.localDate());
LocalTime time = value.query(TemporalQueries.localTime());

System.out.println(date); // 2025-07-05
System.out.println(time); // 09:30
~~~

This is an **illustrative snippet**; it requires importing `java.time.LocalDate`, `java.time.LocalDateTime`, `java.time.LocalTime`, and `java.time.temporal.TemporalQueries`.

A query can return **a complex object, enum, string, boolean, or domain data**, rather than being limited to integers like a `TemporalField`. It is the **Strategy Pattern** for querying information, allowing the same rule to be reused across multiple temporal types **whenever the type supplies the required data**.

## 2. Concept Tree: TemporalAccessor, Temporal, TemporalQuery, and TemporalAdjuster

### 2.1. TemporalAccessor: Interface for Reading Temporal Fields

`java.time.temporal.TemporalAccessor` represents an object from which temporal fields can be **read**. Key methods:

~~~java
boolean isSupported(TemporalField field);
long getLong(TemporalField field);
int get(TemporalField field);
<R> R query(TemporalQuery<R> query);
~~~

`TemporalAccessor` **does not promise** every field is supported. For example, `LocalDate` supports `ChronoField.DAY_OF_MONTH`, but cannot provide `ChronoField.HOUR_OF_DAY`.

Illustrative snippet:

~~~java
TemporalAccessor temporal = LocalDate.of(2025, 7, 5);

boolean hasDay = temporal.isSupported(ChronoField.DAY_OF_MONTH);
boolean hasHour = temporal.isSupported(ChronoField.HOUR_OF_DAY);

// hasDay == true, hasHour == false.
~~~

If you want to retrieve a numeric field that might not be supported, check `isSupported` first or define error behavior according to your application contract. `getLong`/`get` can throw `UnsupportedTemporalTypeException` or `DateTimeException` when a field is missing or a value is invalid.

### 2.2. Temporal: Readable and Adjustable

`Temporal` extends `TemporalAccessor`, adding the ability to produce adjusted values via operations like `with`, `plus`, and `minus`. Most core date-time classes are immutable: adjusting returns a **new value**, leaving the old value unchanged.

**`TemporalQuery` is not for modifying temporals.** If the goal is to retrieve information, use a query. If the goal is to adjust a date-time, look to `TemporalAdjuster`, `TemporalAmount`, or specific methods like `plusDays`.

### 2.3. TemporalField: Accessing Numeric Values

A `TemporalField` such as `ChronoField.MONTH_OF_YEAR` describes a numeric field in a date-time object.

~~~java
LocalDate date = LocalDate.of(2025, 7, 5);
int month = date.get(ChronoField.MONTH_OF_YEAR);
// 7
~~~

`TemporalField` is especially suitable when you need a numeric field according to a defined convention. However, if you need a `ZoneId`, `LocalDate`, domain object, or complex answer, `TemporalQuery<R>` is the better tool.

### 2.4. TemporalQuery<R>: Functional Query Interface

In Java 8, `TemporalQuery<R>` is a functional interface with a single abstract method:

~~~java
R queryFrom(TemporalAccessor temporal);
~~~

Type `R` is the **result** type, for example:

~~~java
TemporalQuery<LocalDate> dateQuery = TemporalQueries.localDate();
TemporalQuery<ZoneId> zoneQuery = TemporalQueries.zone();
TemporalQuery<Boolean> flagQuery = t -> true;
TemporalQuery<String> labelQuery = t -> "example";
~~~

These are **illustrative snippets**, not a standalone Java file. `flagQuery` and `labelQuery` merely show the generality of type `R`; real queries need logic based on `TemporalAccessor`.

Two valid ways to invoke:

~~~java
LocalDate result1 = TemporalQueries.localDate().queryFrom(temporal);
LocalDate result2 = temporal.query(TemporalQueries.localDate());
~~~

This snippet assumes `temporal` is a `TemporalAccessor` with a date, and both results equal that date. **Prefer `temporal.query(query)`** because it is more readable and lets the `TemporalAccessor` implementation participate in handling the query.

## 3. TemporalQueries: Seven Standard JDK Factories

The `java.time.temporal.TemporalQueries` class provides static factories returning `TemporalQuery` instances:

| Factory | Result `R` | Meaning |
| --- | --- | --- |
| `TemporalQueries.zoneId()` | `ZoneId` | **Strict** query for region/zone stored in the temporal; **does not** treat a plain offset as a zone |
| `TemporalQueries.zone()` | `ZoneId` | **Lenient** query: prefers zone ID, falls back to offset if absent |
| `TemporalQueries.offset()` | `ZoneOffset` | Retrieves UTC offset if the temporal provides one |
| `TemporalQueries.chronology()` | `Chronology` | Retrieves calendar system, such as ISO |
| `TemporalQueries.localDate()` | `LocalDate` | Extracts ISO date part if full date data is present |
| `TemporalQueries.localTime()` | `LocalTime` | Extracts time part if full time-of-day data is present |
| `TemporalQueries.precision()` | `TemporalUnit` | Retrieves the **smallest unit supported by the temporal type** |

Each of these methods returns a **query object**, not the queried answer right away. For example:

~~~java
TemporalQuery<ZoneId> q = TemporalQueries.zone();
ZoneId result = someTemporal.query(q);
~~~

This is an **illustrative snippet** with `someTemporal` as a `TemporalAccessor`. Query objects can be passed to methods, assigned to fields, or reused.

### 3.1. Why Are There Both zoneId and zone?

Because a **region** like `Europe/Paris` differs from a **fixed offset** like `+01:00`. An `OffsetDateTime` only retains an offset; a `ZonedDateTime` retains a `ZoneId`. When writing a function shared between both types, the application must decide:

- Accept only a true region zone ID? Use `zoneId()`.
- Accept a `ZoneOffset` if no zone ID is present? Use `zone()`.
- Need only the UTC offset amount? Use `offset()`.

**Do not equate an offset with regional time-zone rules that have DST.** For future schedules, a fixed offset is insufficient to derive how a region's time shifts over time.

### 3.2. Results Are Allowed to Be Null

Many standard queries intentionally return `null` when data is unavailable:

~~~java
LocalDate date = LocalTime.NOON.query(
        TemporalQueries.localDate());
// null

ZoneId zone = LocalDateTime.now().query(
        TemporalQueries.zone());
// null
~~~

This is an **illustrative snippet**; `zone == null` does not depend on wall-clock time because `LocalDateTime` holds no zone information. Still, avoid using `now()` in tests needing fixed expected values; the runnable sections later use preconstructed values.

**Null means "could not be retrieved per the query contract", not necessarily that the input value itself was null.** A valid `TemporalAccessor` can simply lack a component the caller asked for.

## 4. Strict ZoneId, Lenient Zone, and Offset: Comparison by Example

Consider three objects showing the same clock time `09:30` with different time-zone information:

~~~java
LocalDateTime local =
        LocalDateTime.of(2025, 7, 5, 9, 30);

OffsetDateTime offset = OffsetDateTime.of(
        2025, 7, 5, 9, 30, 0, 0,
        ZoneOffset.ofHours(7));

ZonedDateTime zoned = ZonedDateTime.of(
        2025, 7, 5, 9, 30, 0, 0,
        ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

This is an **illustrative snippet**. Given the three variables above:

| Query | `local` | `offset` | `zoned` |
| --- | --- | --- | --- |
| `zoneId()` | `null` | `null` | `Asia/Ho_Chi_Minh` |
| `zone()` | `null` | `+07:00` | `Asia/Ho_Chi_Minh` |
| `offset()` | `null` | `+07:00` | `+07:00` |

### 4.1. Strict zoneId() Does Not Pull Offset from OffsetDateTime

~~~java
ZoneId strict = offset.query(TemporalQueries.zoneId());
ZoneId lenient = offset.query(TemporalQueries.zone());

// strict == null
// lenient.equals(ZoneOffset.ofHours(7)) == true
~~~

Reason: `OffsetDateTime` represents an offset and does not store a region zone. `zone()` is designed to **fall back** to the offset. The return type name `ZoneId` does not guarantee the concrete value is always a region with its own rules; `ZoneOffset` is also a subclass of `ZoneId`.

### 4.2. ZonedDateTime Has Both Zone and Current Offset

~~~java
ZoneId region = zoned.query(TemporalQueries.zoneId());
ZoneOffset currentOffset = zoned.query(TemporalQueries.offset());
~~~

When a specific region and date-time are known, the object can provide the active offset. For the `Asia/Ho_Chi_Minh` example on 2025-07-05, the offset is `+07:00`.

A `ZoneId` like `Asia/Ho_Chi_Minh` still differs in meaning from the string `+07:00`: regional time-zone rules can change historically or through time-zone database updates. Do not build long-term scheduling logic solely on an offset extracted at **a single point in time**.

### 4.3. Instant Does Not Inherently Have a ZoneId

~~~java
Instant instant = Instant.parse("2025-07-05T02:30:00Z");

ZoneId zone = instant.query(TemporalQueries.zone());
// null
~~~

`Instant` knows a UTC point in time, **not a local display region**. If you need to ask the date in Vietnam:

~~~java
LocalDate dateInVietnam =
        instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
                .query(TemporalQueries.localDate());
// 2025-07-05
~~~

This is an illustrative snippet. **You must pick a zone first**; querying a local date directly from `Instant` will not guess a time zone.

## 5. localDate() and localTime(): Soft Extraction When Sufficient Fields Exist

### 5.1. localDate()

`TemporalQueries.localDate()` checks for date information corresponding to `ChronoField.EPOCH_DAY` and builds a `LocalDate` if the temporal provides the appropriate field.

~~~java
LocalDateTime dateTime =
        LocalDateTime.of(2025, 7, 5, 9, 30);

LocalDate date = dateTime.query(TemporalQueries.localDate());
// 2025-07-05
~~~

`YearMonth.of(2025,7)` has no specific day, so querying `localDate()` will not fabricate a default first/last day of the month. If you want **the last day of the month**, that is an **explicit business rule you must write**, not a feature of `localDate()`.

~~~java
YearMonth ym = YearMonth.of(2025, 7);

LocalDate missing = ym.query(TemporalQueries.localDate());
// null

LocalDate lastDay = ym.atEndOfMonth();
// 2025-07-31
~~~

This is an **illustrative snippet**, using `java.time.YearMonth`. Calling `atEndOfMonth` is an application decision, not default query behavior.

### 5.2. localTime()

`TemporalQueries.localTime()` relies on `ChronoField.NANO_OF_DAY` when complete time-of-day data exists:

~~~java
OffsetDateTime timestamp =
        OffsetDateTime.parse("2025-07-05T09:30:00+07:00");

LocalTime time = timestamp.query(TemporalQueries.localTime());
// 09:30
~~~

Distinguish carefully: `09:30` here is the **local time associated with the existing offset**, not necessarily UTC time. If you want the wall-clock time in another region, convert the `OffsetDateTime` at the **same instant** to the desired zone before extracting localTime.

### 5.3. Standard Queries vs. `from` Conversions Differ in Failure Mode

Method references like `LocalDate::from` and `LocalTime::from` are also valid `TemporalQuery` instances:

~~~java
LocalDate dateA = dateTime.query(TemporalQueries.localDate());
LocalDate dateB = dateTime.query(LocalDate::from);
~~~

When the temporal contains full date information, the results are equivalent.

However, if there is no date:

~~~java
LocalDate soft =
        LocalTime.NOON.query(TemporalQueries.localDate());
// soft == null

// The following call throws DateTimeException:
// LocalTime.NOON.query(LocalDate::from);
~~~

Choose according to your contract:

- **Data may be absent** and missingness should be represented by `null` or `Optional`: use the corresponding soft query.
- **Date data is mandatory** and missing data must be an error: use `LocalDate::from` or check and throw an explicit exception.

Do not treat every `DateTimeException` as proof that the user entered a malformed date; the caller may simply have requested a component that **does not exist** in that temporal type.

## 6. chronology() and precision(): True Meaning of Both Queries

### 6.1. chronology() — The Value's Calendar System

`TemporalQueries.chronology()` returns a `Chronology` if the object has a calendar system concept. Examples:

~~~java
Chronology iso = LocalDate.of(2025, 7, 5)
        .query(TemporalQueries.chronology());

Chronology none = LocalTime.NOON
        .query(TemporalQueries.chronology());

// iso == IsoChronology.INSTANCE
// none == null
~~~

This is an **illustrative snippet**; it requires importing `java.time.chrono.Chronology` and `java.time.chrono.IsoChronology`.

Not all `TemporalAccessor` instances belong to the ISO calendar. `ChronoLocalDate` or classes from other chronologies can represent dates in different calendar systems. If a custom query relies on ISO `LocalDate`, **document the supported scope** or explicitly convert via epoch day.

### 6.2. precision() — Smallest Unit Supported by the Data Type

~~~java
TemporalUnit datePrecision = LocalDate.of(2025, 7, 5)
        .query(TemporalQueries.precision());

TemporalUnit timePrecision = LocalTime.NOON
        .query(TemporalQueries.precision());

// datePrecision == ChronoUnit.DAYS
// timePrecision == ChronoUnit.NANOS
~~~

This is an **illustrative snippet**; it requires importing `TemporalUnit` and `ChronoUnit`.

Standard results:

| Type | `TemporalQueries.precision()` |
| --- | --- |
| `LocalDate` | `ChronoUnit.DAYS` |
| `LocalTime` | `ChronoUnit.NANOS` |
| `LocalDateTime` | `ChronoUnit.NANOS` |
| `OffsetDateTime` | `ChronoUnit.NANOS` |
| `ZonedDateTime` | `ChronoUnit.NANOS` |
| `Instant` | `ChronoUnit.NANOS` |
| `YearMonth` | `ChronoUnit.MONTHS` |

**Important warning:** `precision()==NANOS` means **the data type supports nanosecond resolution**; it does not prove the actual system clock measures with 1 ns accuracy. Nor does it prove your application's JSON serializer, JDBC driver, or SQL column preserves all nine fractional second digits.

### 6.3. A Null Chronology Is Not Necessarily an Error

`LocalTime` has no date/calendar, so `chronology()` is `null`; `Instant` is a timeline point, so it also has no local chronology. Model the concepts accurately before concluding "this temporal is invalid".

### 6.4. Custom Queries Can Inspect Chronology

If a business rule applies **only** to the ISO calendar, you can require `temporal.query(TemporalQueries.chronology())` to equal `IsoChronology.INSTANCE` or convert to `LocalDate` per permitted rules. Do not blindly apply `ChronoField.YEAR` across calendar systems without understanding the chronology, because year numbers can mean different things.

## 7. Writing Custom TemporalQueries with Lambdas

### 7.1. Example: Classifying Weekends

A query can return a `String` describing whether a date is a weekend or weekday. Use `TemporalQueries.localDate()` to extract the date when present, then evaluate:

~~~java
TemporalQuery<String> dayKind = temporal -> {
    LocalDate date = temporal.query(TemporalQueries.localDate());
    if (date == null) {
        return "NO_DATE";
    }
    int dayOfWeek = date.getDayOfWeek().getValue();
    return dayOfWeek >= 6 ? "WEEKEND" : "WEEKDAY";
};
~~~

This is an **illustrative snippet** requiring `TemporalQuery`, `TemporalQueries`, and `LocalDate`.

~~~java
String weekend = LocalDate.of(2025, 7, 5).query(dayKind);
// WEEKEND

String unknown = LocalTime.NOON.query(dayKind);
// NO_DATE
~~~

Here Saturday/Sunday in ISO is treated as weekend. **That is an illustrative rule**, not the working-day definition for every country, company, or holiday calendar. Real applications may require a Holiday Calendar or workweek configuration.

### 7.2. Why Choose a Query Returning String Instead of Boolean?

A simple `Boolean` type works if you only need true/false and missing data is treated as false. However, a `TemporalAccessor` without a date **is not equivalent to "not a weekend"**.

You can represent three states:

- `"WEEKEND"`.
- `"WEEKDAY"`.
- `"NO_DATE"`.

This is an easy policy to express with `String`, though in larger systems an **enum** or dedicated result type can provide stronger type safety. The lesson is that type `R` of `TemporalQuery<R>` is determined by the information you need to communicate.

### 7.3. Storing Stateless Queries in static final Fields

When a query holds no mutable state, it can be reused:

~~~java
private static final TemporalQuery<String> DAY_KIND = temporal -> {
    LocalDate date = temporal.query(TemporalQueries.localDate());
    if (date == null) return "NO_DATE";
    return date.getDayOfWeek().getValue() >= 6
            ? "WEEKEND" : "WEEKDAY";
};
~~~

This is an **illustrative declaration inside a class**, not a standalone source file. Java 8 supports lambdas for this interface, avoiding a dedicated class just to implement a simple method.

### 7.4. Custom Queries Can Return Types Other Than String

For example, finding the Monday **after** the queried date:

~~~java
TemporalQuery<LocalDate> nextMonday = temporal -> {
    LocalDate date = temporal.query(TemporalQueries.localDate());
    if (date == null) {
        return null;
    }
    return date.with(TemporalAdjusters.next(DayOfWeek.MONDAY));
};
~~~

Illustrative snippet requiring `TemporalAdjusters` and `DayOfWeek`. It returns a `LocalDate`:

~~~java
LocalDate saturday = LocalDate.of(2025, 7, 5);
LocalDate next = saturday.query(nextMonday);
// 2025-07-07
~~~

**`TemporalAdjusters.next(MONDAY)` is always strictly the following Monday**, so if the input is already Monday, the result is **Monday of next week**. If you want today-or-next Monday, pick `TemporalAdjusters.nextOrSame(MONDAY)`. That semantic distinction is critical in work calendars.

## 8. Querying with a Dedicated Class Instead of a Lambda

Lambdas work well for short, pure, straightforward logic. When a query involves multiple policies, needs documentation, or is reused across modules, a class implementing `TemporalQuery<R>` is a clear choice.

~~~java
public final class WorkingDayQuery
        implements TemporalQuery<Boolean> {

    @Override
    public Boolean queryFrom(TemporalAccessor temporal) {
        LocalDate date =
                temporal.query(TemporalQueries.localDate());

        if (date == null) {
            return null;
        }

        int isoDay = date.getDayOfWeek().getValue();
        return isoDay >= 1 && isoDay <= 5;
    }
}
~~~

This is an **illustrative standalone class** (requires importing `java.time.LocalDate`, `java.time.temporal.TemporalAccessor`, `TemporalQuery`, `TemporalQueries`). It demonstrates a Monday–Friday policy, not yet including public holidays. The wrapper return type `Boolean` permits `null` when the date is missing.

If you do not want `null` in your domain, define an enum or use `Optional<Boolean>`; do not use primitive `boolean` if business logic requires an "unknown" state.

### 8.1. Contract of queryFrom

An implementation should:

1. **Not mutate** the input `TemporalAccessor`.
2. Perform **read-only** logic.
3. Be **thread-safe** if the same query instance is used across multiple threads; prefer immutable/stateless design.
4. Document clearly whether the result can be `null`.
5. Document which temporal types are supported and when `DateTimeException` is thrown.
6. Not assume every temporal contains an ISO date, local time, or zone.

If the query's logic needs I/O, mutable state, or external systems, consider separating the service layer from `TemporalQuery`. Queries are most valuable when small, stable, easy to test, and reusable.

### 8.2. Do Not Recursively Call the Query Itself from queryFrom

This is a **counterexample** causing recursion:

~~~java
// WRONG: the same query calls itself again.
TemporalQuery<String> recursive = new TemporalQuery<String>() {
    @Override
    public String queryFrom(TemporalAccessor temporal) {
        return temporal.query(this);
    }
};
~~~

From `temporal.query(recursive)`, the implementation delegates back to `recursive.queryFrom(temporal)`, retrieving no new information and risking stack overflow. Custom queries should invoke **other component queries** such as `TemporalQueries.localDate()` or read actual fields, never themselves.

### 8.3. Do Not Override TemporalAccessor.query Incorrectly

A custom temporal class may need to supply its own `chronology`, `zoneId`, or `precision`. `TemporalAccessor` has special default behavior for these built-in queries; a custom implementation must follow the Javadoc carefully and usually delegate remaining queries to `TemporalAccessor.super.query(query)`.

This lesson **does not require implementing a custom `TemporalAccessor`** to learn custom queries. When you only need a new retrieval rule, writing a `TemporalQuery` is sufficient and much safer.

## 9. Return null, Optional, or Throw an Error When Data Is Insufficient?

No single policy fits every query, yet consistency with the contract is essential.

### 9.1. Null Is How Standard Queries Represent Missing Data

~~~java
LocalDate date = LocalTime.NOON.query(
        TemporalQueries.localDate());
// null
~~~

Some built-in queries accept missing data and return `null`; in downstream steps, do not call `date.getDayOfWeek()` without a null check.

### 9.2. Optional in Custom Queries

You can design a query to return `Optional<LocalDate>` instead of `null`:

~~~java
TemporalQuery<Optional<LocalDate>> optionalDate =
        temporal -> Optional.ofNullable(
                temporal.query(TemporalQueries.localDate()));
~~~

This is an **illustrative snippet** requiring `java.util.Optional`. The result is a present or empty `Optional`, convenient when callers want `map`/`orElse`.

Do not wrap `Optional` multiple layers unnecessarily. For instance, `Optional<Optional<LocalDate>>` usually signals an unclear API.

### 9.3. Required Field: Transparent Error

If a business query is only valid on temporals containing a date, it can throw `DateTimeException` when no date is present:

~~~java
TemporalQuery<LocalDate> requiredDate = temporal -> {
    LocalDate date = temporal.query(TemporalQueries.localDate());
    if (date == null) {
        throw new DateTimeException(
                "Temporal does not contain an ISO date");
    }
    return date;
};
~~~

This is an **illustrative snippet** requiring `DateTimeException`. This policy prevents silently treating a nonexistent date as a dummy date. Never turn `null` into today's date (`LocalDate.now()`) unless business rules demand it; doing so produces values that vary with run time and time zone.

### 9.4. Decision Guide for Callers

| Policy | Design | When appropriate |
| --- | --- | --- |
| Missing returns `null` | `TemporalQuery<LocalDate>` | Low-level queries where callers enforce null rules |
| Missing returns `Optional.empty` | `TemporalQuery<Optional<LocalDate>>` | Domain wants explicit presence/absence representation |
| Missing throws error | `TemporalQuery<LocalDate>` + `DateTimeException` | Temporal is required to contain a date |
| Missing assigns label | `TemporalQuery<String>` | Classification result used in reporting |
| Missing uses fallback date | Custom query with explicit policy | Only when business requirements specify a valid fallback |

**Do not assume a `null` query result means the `TemporalAccessor` itself was `null`:** the input object typically exists, yet lacks the queried capability.

## 10. Combining TemporalQuery with DateTimeFormatter

`DateTimeFormatter` does more than turn text into a temporal for manual field extraction. Java 8 supports:

~~~java
<T> T parse(CharSequence text, TemporalQuery<T> query);
~~~

This is a **conceptual signature** of the overload on `DateTimeFormatter`. For example, parse an ISO date string and obtain a `LocalDate` directly:

~~~java
LocalDate date = DateTimeFormatter.ISO_LOCAL_DATE.parse(
        "2025-07-05",
        LocalDate::from);
// 2025-07-05
~~~

The method reference `LocalDate::from` is a strict query; strings lacking full date information or having bad formatting are rejected with the corresponding exception.

### 10.1. Returning a Business Result Directly During Parse

~~~java
TemporalQuery<String> weekendKind = temporal -> {
    LocalDate date = temporal.query(TemporalQueries.localDate());
    if (date == null) return "NO_DATE";
    return date.getDayOfWeek().getValue() >= 6
            ? "WEEKEND" : "WEEKDAY";
};

String kind = DateTimeFormatter.ISO_LOCAL_DATE.parse(
        "2025-07-05",
        weekendKind);
// WEEKEND
~~~

This is an **illustrative snippet**. The formatter parses the string into a temporal structure and immediately applies the query; no manual string slicing to compute the weekday from year-month-day is needed.

### 10.2. Queries Do Not Alter Text Content or Time Zones

A query only reads the parsed result. If the input string contains an offset and needs conversion to another region, offset/zone conversion is a **separate business operation**. Do not expect `TemporalQueries.localDate()` to automatically shift the date to the machine's running time zone.

### 10.3. Parsing an Offset-less Timestamp Does Not Produce an Instant

~~~java
LocalDateTime local = LocalDateTime.parse(
        "2025-07-05T09:30:00");
~~~

This is an **illustrative snippet**. A local value is insufficient to pinpoint a UTC instant. Querying `zone()` returns `null` because the input provided no zone. If an `Instant` is needed, combine with a zone/offset per application contract; never attach `UTC` arbitrarily.

## 11. Distinguishing Query, Adjuster, Clock, and TemporalAmount

An API is easy to use properly when method names reflect intent:

| Tool | Takes what? | Returns what? | Purpose |
| --- | --- | --- | --- |
| `TemporalQuery<R>` | `TemporalAccessor` | `R` | Read, extract, classify |
| `TemporalQueries` | No arguments or static factories | Built-in queries | Zone/date/time/precision/chronology |
| `TemporalAdjuster` | `Temporal` | Adjusted `Temporal` | Change date/time according to a rule |
| `TemporalAdjusters` | Rule arguments such as weekday | Adjuster | E.g., move to next Monday |
| `TemporalAmount` | Amounts such as `Period`/`Duration` | Amount to add/subtract | Calendar or elapsed time |
| `Clock` | `Clock` instance | `Instant` and zone from time source | Testable reading of "now" |

### 11.1. A Query Can Use an Adjuster *Internally* Without Being an Adjuster

The custom query `nextMonday` in Section 7 uses `date.with(TemporalAdjusters.next(...))` to **compute** a resulting date. It still returns a `LocalDate` rather than mutating the original date.

If the caller's goal is to adjust a known `LocalDate`, direct syntax is usually clearer:

~~~java
LocalDate date = LocalDate.of(2025, 7, 5);
LocalDate nextMonday =
        date.with(TemporalAdjusters.next(DayOfWeek.MONDAY));
~~~

If the goal is **querying across multiple `TemporalAccessor` types** that may or may not hold a date, `TemporalQuery<LocalDate>` is a useful abstraction.

### 11.2. Clock Is Not a TemporalAccessor

`Clock` is a source for asking the current time and zone, **not** a `TemporalAccessor` date-time object on which to call `query(TemporalQueries...)`.

Proper usage:

~~~java
Clock fixed = Clock.fixed(
        Instant.parse("2025-07-05T02:30:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"));

LocalDateTime local = LocalDateTime.now(fixed);
LocalDate date = local.query(TemporalQueries.localDate());
// 2025-07-05
~~~

This is an illustrative snippet. For logic depending on "now", inject `Clock` into services so tests can use a fixed clock and avoid depending on the machine's default time zone.

### 11.3. The Precision Query Is Not the Accuracy of Clock

`LocalDateTime.now(clock).query(TemporalQueries.precision())` may return `ChronoUnit.NANOS` because the **`LocalDateTime` type** supports nanoseconds. That **does not prove** the clock measured accurately to one nanosecond, nor does it say anything about the precision of the application's database or JSON layer.

## 12. Complete Java 8 Program: Built-in Queries and Custom Queries

Save the following as **TemporalQueryDemo.java**. The code has been verified with `javac --release 8` and runs on current JDKs. The program uses fixed values only, independent of the system clock or locale, so its output is deterministic.

~~~java
import java.time.*;
import java.time.chrono.IsoChronology;
import java.time.format.DateTimeFormatter;
import java.time.temporal.*;

public class TemporalQueryDemo {
    private static final TemporalQuery<String> DAY_KIND = temporal -> {
        LocalDate date = temporal.query(TemporalQueries.localDate());
        if (date == null) {
            return "NO_DATE";
        }
        return date.getDayOfWeek().getValue() >= 6 ? "WEEKEND" : "WEEKDAY";
    };

    private static final TemporalQuery<String> TIME_PART = temporal -> {
        LocalTime time = temporal.query(TemporalQueries.localTime());
        if (time == null) {
            return "NO_TIME";
        }
        return time.getHour() < 12 ? "MORNING" : "AFTERNOON";
    };

    private static final TemporalQuery<LocalDate> NEXT_MONDAY = temporal -> {
        LocalDate date = temporal.query(TemporalQueries.localDate());
        return date == null ? null
                : date.with(TemporalAdjusters.next(DayOfWeek.MONDAY));
    };

    public static void main(String[] args) {
        LocalDate saturday = LocalDate.of(2025, 7, 5);
        LocalDate monday = LocalDate.of(2025, 7, 7);
        LocalTime clockTime = LocalTime.of(15, 45);
        LocalDateTime local = LocalDateTime.of(2025, 7, 5, 9, 30);
        OffsetDateTime offset = OffsetDateTime.of(
                2025, 7, 5, 9, 30, 0, 0, ZoneOffset.ofHours(7));
        ZoneId hcm = ZoneId.of("Asia/Ho_Chi_Minh");
        ZonedDateTime zoned = ZonedDateTime.of(
                2025, 7, 5, 9, 30, 0, 0, hcm);
        Instant instant = Instant.parse("2025-07-05T02:30:00Z");

        System.out.println("local date = "
                + local.query(TemporalQueries.localDate()));
        System.out.println("local time = "
                + local.query(TemporalQueries.localTime()));
        System.out.println("local zone = "
                + local.query(TemporalQueries.zone()));
        System.out.println("OffsetDateTime zoneId = "
                + offset.query(TemporalQueries.zoneId()));
        System.out.println("OffsetDateTime zone = "
                + offset.query(TemporalQueries.zone()));
        System.out.println("OffsetDateTime offset = "
                + offset.query(TemporalQueries.offset()));
        System.out.println("ZonedDateTime zoneId = "
                + zoned.query(TemporalQueries.zoneId()));
        System.out.println("ZonedDateTime offset = "
                + zoned.query(TemporalQueries.offset()));
        System.out.println("LocalDate precision DAYS = "
                + (saturday.query(TemporalQueries.precision())
                        == ChronoUnit.DAYS));
        System.out.println("LocalDateTime precision NANOS = "
                + (local.query(TemporalQueries.precision())
                        == ChronoUnit.NANOS));
        System.out.println("LocalDate ISO chronology = "
                + (saturday.query(TemporalQueries.chronology())
                        == IsoChronology.INSTANCE));
        System.out.println("LocalTime chronology = "
                + clockTime.query(TemporalQueries.chronology()));
        System.out.println("Instant local date = "
                + instant.query(TemporalQueries.localDate()));
        System.out.println("Instant date in HCM = "
                + instant.atZone(hcm).query(TemporalQueries.localDate()));
        System.out.println("Saturday kind = " + saturday.query(DAY_KIND));
        System.out.println("Monday kind = " + monday.query(DAY_KIND));
        System.out.println("LocalTime kind = " + clockTime.query(DAY_KIND));
        System.out.println("Local date-time part = " + local.query(TIME_PART));
        System.out.println("LocalDate time part = "
                + saturday.query(TIME_PART));
        System.out.println("Next Monday after Saturday = "
                + saturday.query(NEXT_MONDAY));
        System.out.println("Next Monday after Monday = "
                + monday.query(NEXT_MONDAY));
        System.out.println("Parsed Saturday kind = "
                + DateTimeFormatter.ISO_LOCAL_DATE.parse(
                        "2025-07-05", DAY_KIND));
        System.out.println("Direct queryFrom same result = "
                + DAY_KIND.queryFrom(saturday).equals(
                        saturday.query(DAY_KIND)));
        try {
            clockTime.query(LocalDate::from);
            System.out.println("Strict date conversion = success");
        } catch (DateTimeException ex) {
            System.out.println("Strict date conversion = DateTimeException");
        }
        System.out.println("Original Saturday = " + saturday);
    }
}
~~~

Compile with a JDK supporting `--release 8` and run:

~~~bash
javac --release 8 TemporalQueryDemo.java
java TemporalQueryDemo
~~~

**Verified stdout:**

~~~text
local date = 2025-07-05
local time = 09:30
local zone = null
OffsetDateTime zoneId = null
OffsetDateTime zone = +07:00
OffsetDateTime offset = +07:00
ZonedDateTime zoneId = Asia/Ho_Chi_Minh
ZonedDateTime offset = +07:00
LocalDate precision DAYS = true
LocalDateTime precision NANOS = true
LocalDate ISO chronology = true
LocalTime chronology = null
Instant local date = null
Instant date in HCM = 2025-07-05
Saturday kind = WEEKEND
Monday kind = WEEKDAY
LocalTime kind = NO_DATE
Local date-time part = MORNING
LocalDate time part = NO_TIME
Next Monday after Saturday = 2025-07-07
Next Monday after Monday = 2025-07-14
Parsed Saturday kind = WEEKEND
Direct queryFrom same result = true
Strict date conversion = DateTimeException
Original Saturday = 2025-07-05
~~~

### 12.1. Cross-Checking Output: Date/Time and Zone

1. `LocalDateTime` has date `2025-07-05` and time `09:30`, yet zone is `null`.
2. `OffsetDateTime` has offset `+07:00`, so `zone()` and `offset()` return the offset, whereas strict `zoneId()` returns `null`.
3. `ZonedDateTime` has region `Asia/Ho_Chi_Minh` and active offset `+07:00`. These are two different kinds of information.

### 12.2. Cross-Checking Output: Chronology/Precision

4. `LocalDate` supports resolution down to `DAYS`; `LocalDateTime` supports down to `NANOS`. Both enum identity checks return `true`.
5. `LocalDate` belongs to `IsoChronology`; `LocalTime` has no calendar so `chronology()` returns `null`.
6. `Instant` contains no local date: direct querying returns `null`. After attaching a `ZoneId`, the local date becomes `2025-07-05`.

### 12.3. Cross-Checking Output: Custom Queries

7. 2025-07-05 is Saturday, so `DAY_KIND` returns `WEEKEND`; 2025-07-07 is Monday, returning `WEEKDAY`.
8. `LocalTime` has no date, so `DAY_KIND` returns `NO_DATE` rather than assuming it belongs to any working day.
9. `LocalDateTime` at 09:30 is classified as `MORNING`; `LocalDate` lacks time so `TIME_PART` returns `NO_TIME`.
10. `TemporalAdjusters.next(MONDAY)` gives the next Monday: after Saturday Jul 05 it is Jul 07, whereas after Monday Jul 07 it is Jul 14.
11. `DateTimeFormatter.parse(text, DAY_KIND)` applies the query directly to the parsed data, producing `WEEKEND`.
12. Querying via `DAY_KIND.queryFrom(saturday)` and `saturday.query(DAY_KIND)` yields the same label.
13. `LocalDate::from` requires complete date information; calling it on `LocalTime` throws `DateTimeException`, so the program catches and prints the exception name.
14. The original `saturday` remains unchanged after all queries — queries only extract/compute results.

## 13. Common Mistakes When Using TemporalQuery

### Mistake 1 — Confusing Querying with Modifying the Object

`temporal.query(...)` returns information; it does not modify the date-time. If you need to advance to Monday or add days, use an adjuster/`plusDays`/`with` matching your intent.

### Mistake 2 — Assuming Every TemporalAccessor Contains a Date

`LocalTime` and `Instant` may not provide a local date; `TemporalQueries.localDate()` can return `null`. To get the date of an `Instant`, pick a zone first and then extract.

### Mistake 3 — Confusing zoneId() with zone()

`zoneId()` is strict and does not fall back to an offset. For an `OffsetDateTime` with `+07:00`: strict returns `null`, while lenient `zone()` returns `+07:00`.

### Mistake 4 — Thinking a ZoneOffset Is Always a Region ZoneId

An offset `+07:00` tells you nothing about regional rules like `Asia/Ho_Chi_Minh`, nor can it tell whether a region observes DST. Store a real `ZoneId` if the business needs a region.

### Mistake 5 — Missing Null Checks

Many built-in queries return `null` when data is absent. Calling `date.getYear()` immediately after a query that may lack data causes a NullPointerException. Define the policy at the boundary.

### Mistake 6 — Using LocalDate::from Thinking It Returns Null on Missing Dates

`LocalDate::from` is the strict option; it can throw `DateTimeException`. Use `TemporalQueries.localDate()` if missing data should return `null`.

### Mistake 7 — Confusing precision() with Physical Accuracy

`ChronoUnit.NANOS` describes the representational capability of the type; it does not prove the physical clock is accurate to one nanosecond or that the database stores all nine fractional digits.

### Mistake 8 — Thinking a Null chronology() Means an Invalid Temporal Object

`LocalTime` has no calendar system. A `null` chronology can be completely normal.

### Mistake 9 — Query Recursively Calling Itself

Inside `queryFrom`, calling `temporal.query(this)` causes the same query to invoke itself repeatedly, risking a stack overflow. Invoke **other** component queries or read supported fields directly.

### Mistake 10 — Reading Unsupported ChronoFields Without Checking

Not every temporal provides `EPOCH_DAY`, `NANO_OF_DAY`, or `OFFSET_SECONDS`. Use `isSupported`/`TemporalQueries` or fail fast with a transparent error.

### Mistake 11 — Using a Query with Mutable State Across Multiple Threads

The `TemporalQuery.queryFrom` contract requires thread safety; avoid storing unsynchronized mutable caches or sharing mutable buffers. Stateless/immutable queries are usually best.

### Mistake 12 — Using LocalDate.now() as an Automatic Fallback

If a temporal lacks a date, implicitly pulling "today" makes results vary by clock and time zone. Only use a fallback under an explicit contract, injecting `Clock` if needed.

### Mistake 13 — Treating a Weekend Query as a Global Working-Day Definition

Saturday/Sunday are not non-working days everywhere, and there are public holidays and shift schedules. The illustrative `DAY_KIND` query follows ISO weekends, not a complete business calendar.

### Mistake 14 — Confusing TemporalQuery with TemporalAdjuster

Queries return general results; adjusters produce new dates/times from temporals. Keeping responsibilities separate makes APIs easier to understand.

### Mistake 15 — Ignoring the Calendar System

Non-ISO `TemporalAccessor` values may use another chronology. If a custom query only applies to ISO, verify or clearly document that requirement. Do not blindly apply ISO intuition to a different calendar system.

### Mistake 16 — Writing Queries Returning Generic Object

`TemporalQuery<Object>` forces callers into unsafe casts. Use `TemporalQuery<LocalDate>`, `TemporalQuery<String>`, or a specific domain type so the compiler can help.

### Mistake 17 — Confusing parse(text,query) with Default Parsing

`DateTimeFormatter.parse(text,query)` applies the query to the parsed data. If the text lacks required components or violates the format, it can still throw `DateTimeParseException` without filling gaps using the machine's zone.

### Mistake 18 — Writing a Custom Query When a Short, Clear Getter Already Exists

With a known `LocalDate`, `date.getDayOfWeek()` is usually simpler than writing a custom query. Custom queries shine when encapsulating reusable policies, working across multiple temporal types, or integrating with `DateTimeFormatter`.

## 14. Checklist for Designing a Good Custom TemporalQuery

1. **Input:** does the query accept any `TemporalAccessor` or only certain types?
2. **Required data:** date, time, offset, zone, chronology, which fields?
3. **Missing-data behavior:** return `null`, `Optional`, an enum `NO_DATA`, or throw an error?
4. **Time-zone semantics:** if extracting a date from an `Instant`, where does the zone come from?
5. **Chronology:** ISO-only or supporting multiple calendar systems?
6. **Resolution:** does it depend on minutes/seconds or only on the date?
7. **No recursion:** could the query accidentally invoke itself?
8. **Read-only:** does not mutate the input temporal or external state?
9. **Thread-safe:** any shared mutation across threads?
10. **Functional interface:** is a lambda or a dedicated class better?
11. **Readability:** is there a simpler getter or built-in query?
12. **Typed result:** using `TemporalQuery<R>` with a concrete `R`?
13. **Preserved semantics:** any confusion between `zoneId`, `offset`, `instant`, and `local`?
14. **Test missing data:** verify `LocalTime` or `Instant` when the query needs a date?
15. **Test date-only/time-only:** cover all expected input types?
16. **Test zones:** distinguish `OffsetDateTime` and `ZonedDateTime`?
17. **Test formatter:** `parse` with the query on both valid and invalid strings?
18. **Document policies:** especially weekends, holidays, and business calendars?

### 14.1. Minimum Test Suite

| Input | Query | Expected |
| --- | --- | --- |
| `LocalDate.of(2025,7,5)` | `localDate()` | `2025-07-05` |
| `LocalTime.NOON` | `localDate()` | `null` |
| `LocalTime.NOON` | `LocalDate::from` | `DateTimeException` |
| `LocalDateTime` | `zone()` | `null` |
| `OffsetDateTime` | `zoneId()` | `null` |
| `OffsetDateTime` | `zone()` | Corresponding offset |
| `ZonedDateTime` | `zoneId()` | Stored region or zone |
| `Instant` | `localDate()` | `null` |
| `Instant.atZone(zone)` | `localDate()` | Local date in that region |
| `LocalDate` | `precision()` | `DAYS` |
| `LocalDateTime` | `precision()` | `NANOS` |
| `LocalTime` | `chronology()` | `null` |
| Saturday `2025-07-05` | `DAY_KIND` | `WEEKEND` |
| Monday `2025-07-07` | `DAY_KIND` | `WEEKDAY` |
| Monday `2025-07-07` | `NEXT_MONDAY` | `2025-07-14` |
| ISO date string | `DateTimeFormatter.parse(text,DAY_KIND)` | Label matching the date |
| Temporal without a date | Strict business query | Clear error |
| Query shared across threads | Repeated invocations | No side effects or data races |

## 15. Self-Check Exercises and Answers

**Q1.** How does `TemporalQuery<R>` differ from `TemporalField`?

**Answer:** `TemporalField` describes a numeric field read via `get`/`getLong`; `TemporalQuery<R>` encapsulates query logic on a `TemporalAccessor` and can return **any appropriate type `R`**.

**Q2.** Why does `LocalDateTime.query(TemporalQueries.zone())` return `null`?

**Answer:** Because `LocalDateTime` contains neither a zone nor an offset. The word "Local" does not mean it stores the machine's default time zone.

**Q3.** `OffsetDateTime` has an offset, yet `zoneId()` is still `null` — true or false?

**Answer:** True. `zoneId()` is strict, whereas `zone()` falls back to the offset.

**Q4.** When needing a `LocalDate` from a temporal that may lack a date, what should you use?

**Answer:** `temporal.query(TemporalQueries.localDate())` returns `null` if absent; if a missing date must be an error, use `LocalDate::from` or a custom strict query.

**Q5.** Does `TemporalQueries.precision()` returning `NANOS` on `Instant` mean the running clock measures accurately to 1 ns?

**Answer:** No. It states that the `Instant` type supports nanosecond granularity as its smallest unit, saying nothing about the physical clock's accuracy.

**Q6.** Should you call `temporal.query(this)` inside a query's own `queryFrom`?

**Answer:** No. It can cause infinite recursion. Call other component queries or read fields provided by the temporal.

**Q7.** Should a weekend query return `false` if the temporal only has a time?

**Answer:** Not by default. **Having no date** differs from "a date that is not a weekend"; return `NO_DATE` or an unknown state per the contract.

**Q8.** What does `DateTimeFormatter.ISO_LOCAL_DATE.parse("2025-07-05", DAY_KIND)` do?

**Answer:** Parses the ISO date string and immediately applies the query to return `WEEKEND`, without the caller parsing and querying in two separate steps.

**Q9.** For an input that is already Monday, does `TemporalAdjusters.next(MONDAY)` return today or next week?

**Answer:** Next week. To get today or the next Monday, use `nextOrSame(MONDAY)`.

**Q10.** Does `Instant.query(TemporalQueries.localDate())` automatically use the system time zone to obtain the date?

**Answer:** No. You must pick a zone to construct a `ZonedDateTime` or suitable local representation before extracting the date.

**Q11.** What does `TemporalQueries.chronology()` return on `LocalTime`?

**Answer:** `null`, because `LocalTime` has only time-of-day and specifies no calendar system.

**Q12.** Should a custom query hold mutable state shared across threads?

**Answer:** No, unless properly synchronized with a clear contract. Keep queries stateless, pure, read-only, and thread-safe.

**Q13.** When should you use `TemporalQuery<Optional<LocalDate>>`?

**Answer:** When an API wants to force callers to handle missing dates explicitly rather than passing around `null`. Not every custom query needs to use `Optional`.

**Q14.** Can `TemporalQueries.zone()` return a `ZoneOffset`?

**Answer:** Yes. When a temporal lacks a zone ID yet has an offset, `zone()` falls back to `ZoneOffset`, which is a subclass of `ZoneId`.

**Q15.** Can custom queries be used on formatter output?

**Answer:** Yes. `DateTimeFormatter.parse(text,query)` applies the query after parsing. The result depends on the data resolved by the formatter and the query's contract.

**Q16.** When needing the day of week from a concrete `LocalDate`, must you always create a custom query?

**Answer:** No. `date.getDayOfWeek()` is simpler and more direct. Custom queries are useful when encapsulating reusable policies or working with generic `TemporalAccessor` values.

## 16. Summary

- **`TemporalQuery<R>`** is a **read-only** strategy for extracting or deriving a result of type `R` from a `TemporalAccessor`.
- Prefer writing **`temporal.query(query)`**; `queryFrom(temporal)` is the underlying functional interface method.
- **`TemporalQueries` provides seven factories:** `zoneId`, `zone`, `offset`, `chronology`, `localDate`, `localTime`, and `precision`.
- **Strict `zoneId()` differs from lenient `zone()`**: `OffsetDateTime` can yield `zoneId()==null` while `zone()==offset`.
- **`localDate()`/`localTime()` can return `null`** when data is missing, unlike strict conversions such as `LocalDate::from`.
- **`precision()==NANOS` does not guarantee a clock accurate to 1 ns**; it describes only the smallest unit supported by the temporal type.
- **Custom queries** can return `String`, enum, `Boolean`, `LocalDate`, or `Optional`; define missing-data behavior clearly.
- **Never call the same query recursively from `queryFrom`**, and never mutate the input temporal; stateless/immutable queries ensure thread safety.
- **`DateTimeFormatter.parse(text,query)`** integrates queries directly with parsing date/time strings.
- **`TemporalAdjuster` adjusts**, **`TemporalQuery` queries**, and **`Clock` is the current-time source** — three distinct roles.
- These APIs have been part of `java.time` since Java 8 and **remain current today**.

### Official Reference Documentation

- [Oracle Java SE 8 — TemporalQuery](https://docs.oracle.com/javase/8/docs/api/java/time/temporal/TemporalQuery.html)
- [Oracle Java SE 8 — TemporalQueries: zoneId, zone, offset, chronology, localDate, localTime, precision](https://docs.oracle.com/javase/8/docs/api/java/time/temporal/TemporalQueries.html)
- [Oracle Java SE 8 — TemporalAccessor.query](https://docs.oracle.com/javase/8/docs/api/java/time/temporal/TemporalAccessor.html)
- [Oracle Java SE 8 — DateTimeFormatter](https://docs.oracle.com/javase/8/docs/api/java/time/format/DateTimeFormatter.html)
- [Oracle Java SE 8 — TemporalAdjusters](https://docs.oracle.com/javase/8/docs/api/java/time/temporal/TemporalAdjusters.html)
- [Oracle Java SE 8 — Clock](https://docs.oracle.com/javase/8/docs/api/java/time/Clock.html)
- [Oracle Java SE 25 — TemporalQueries (Current API)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/TemporalQueries.html)
- [Oracle Java SE 25 — TemporalQuery (Current API)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/temporal/TemporalQuery.html)

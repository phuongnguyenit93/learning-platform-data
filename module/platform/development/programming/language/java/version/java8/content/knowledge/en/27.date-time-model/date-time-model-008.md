# Value Comparison and Limits of Using Object Identity in `java.time` (Java 8+)

## 1. Why Must Dates and Times Be Compared by Value?

Two Java objects can represent **the same date**, **the same real point on the timeline**, or **the same local date–time fields** without being the same object in memory. Therefore, with the Java 8+ **java.time** API, the right question is not always "do two references point to the same object?", but rather **"in business semantics, are these two values equal?"**

For example: two independent **LocalDate** objects both hold Feb 1, 2025; two **OffsetDateTime** objects represent 08:00 at UTC+07:00 and 01:00 at UTC; or two **ZonedDateTime** objects share the same `Instant` in different time zones. Such scenarios demand different comparison approaches.

**Learning objectives:**

1. Understand **value-based classes** and why not to rely on object identity.
2. Distinguish **==**, **equals**, **hashCode**, **compareTo**, **isBefore/isAfter/isEqual**, and comparison via **Instant**.
3. Understand the differences among **local date values**, **date–time values with offset/zone**, and **the same actual point in time**.
4. Safely use `java.time` types as `Map`/`Set` keys, and choose the right comparator for `TreeSet`/`TreeMap`.
5. Avoid **synchronized on value-based objects**, **System.identityHashCode**, **IdentityHashMap**, or reasoning based on caching.
6. Verify with standalone Java 17 code, deterministic outputs, and commonly confused cases.

**LocalDate**, **LocalDateTime**, **Instant**, **OffsetDateTime**, **ZonedDateTime**, **Duration**, and **Period** remain supported in modern Java SE. This lesson focuses on still-applicable APIs; most operations have existed since Java 8.

## 2. The Value-Based Class Concept: Value Matters More Than Identity

Java documentation designates many date-time representation classes as **value-based classes**. Key characteristics include:

- An object describes a **value** via its data fields.
- Instances considered equal by **equals** should be treated by applications as **interchangeable** when invoking methods on that type.
- There is no contract guaranteeing that every call to **of(...)**, **parse(...)**, **plusDays(...)**, or a similar factory always allocates an object with a **new reference identity**.
- Conversely, there is no contract guaranteeing that two equal values always share the same reference.
- Core date-time value types are typically **immutable** and **thread-safe**: calculation methods semantically return a new value without mutating the old value's fields.

Example:

~~~java
LocalDate first = LocalDate.of(2025, 2, 1);
LocalDate second = LocalDate.parse("2025-02-01");

System.out.println(first.equals(second)); // true
~~~

**Do not draw conclusions about `first == second`.** Two factory/parse expressions may return different references or be reused by the runtime; what matters is checking whether they represent the same date value.

### Is an Immutable Object Guaranteed to Be Value-Based?

**Do not equate the two concepts.** Immutability states that state cannot be modified after creation; value-based additionally imposes semantic restrictions regarding **object identity**. When `java.time` class documentation specifies value-based, abide by those restrictions.

**Not everything in `java.time` is a "point-in-time value".** For example, **Clock** is a source supplying time to code, whereas **LocalDate** is a calendar date; comparison semantics depend on the type and contract, and no single rule applies blindly across all types without reading the API.

## 3. `==` and `equals`: Two Different Questions

Given two reference variables of a class:

| Expression | Actual question |
| --- | --- |
| **a == b** | Do both references point to the exact same object? |
| **a.equals(b)** | Under the class contract, do both objects hold the same **value**? |
| **Objects.equals(a, b)** | Are both values equal while safely handling null? |
| **a.hashCode()** | Hash code consistent with `equals`, used in `HashMap`/`HashSet`; not object identity |
| **a.compareTo(b)** | Ordering relation defined by the class; not necessarily `Instant` comparison for every type |
| **a.isEqual(b)** | A comparison defined by a specific date-time type; semantics vary by class |

For **LocalDate**, the expressions:

~~~java
LocalDate a = LocalDate.of(2025, 2, 1);
LocalDate b = LocalDate.parse("2025-02-01");

boolean sameDate = a.equals(b);        // true
boolean sameOrder = a.compareTo(b) == 0; // true
~~~

**==** checks only identity and is not a reliable way to test whether two dates are equal. Observing `a == b` evaluate to true or false on particular JDK versions does not establish a general rule.

### Why Is Caching Not Part of Business Logic?

An implementation may cache instances, reuse singletons, or allocate new objects. Such optimizations do not alter **equals** results. Relying on them to check "has this date already been created?" couples code to JVM internals, instantiation paths, and optimizations.

**Rule:** use **equals/Objects.equals** for value equality; use the corresponding temporal comparison methods when ordering or timeline coincidence is the goal.

## 4. `LocalDate`, `LocalTime`, and `LocalDateTime`: Comparing Local Calendar Fields

### `LocalDate` Is a Date, Not an `Instant`

~~~java
LocalDate d1 = LocalDate.of(2025, 2, 1);
LocalDate d2 = LocalDate.parse("2025-02-01");
LocalDate tomorrow = d1.plusDays(1);

System.out.println(d1.equals(d2));      // true
System.out.println(d1.isBefore(tomorrow)); // true
~~~

**LocalDate** stores an ISO calendar date, without time or time zone. **equals** compares the represented date; **isBefore/isAfter** compares order along the calendar date line. `LocalDate`'s **isEqual** is especially useful when comparing against a **ChronoLocalDate** from another calendar system on the same epoch day; section 13 presents this case.

You cannot convert a **LocalDate** into an exact `Instant` using the object alone. You need a time of day and an offset/`ZoneId` per business rules; different time zones can produce different `Instant`s.

### `LocalTime` Is Time Within a Day, Without a Date

~~~java
LocalTime a = LocalTime.of(9, 30);
LocalTime b = LocalTime.parse("09:30");
boolean sameTime = a.equals(b); // true
~~~

**LocalTime** describes hour–minute–second–nanosecond within a day. It has no date, offset, or time zone. Comparing **LocalTime** does not by itself tell which event happened earlier on a global timeline: 09:30 in two different time zones or on two different dates can be different moments.

### `LocalDateTime` Is Date and Time "On the Clock"

~~~java
LocalDateTime a = LocalDateTime.of(2025, 1, 1, 12, 0);
LocalDateTime b = LocalDateTime.parse("2025-01-01T12:00");
boolean sameLocalFields = a.equals(b); // true
~~~

**LocalDateTime** has no offset/zone, so two values equal on local fields **do not determine** whether two events share the same `Instant`. When comparing events globally, first identify the applicable time zone/offset and convert to `Instant`.

**Do not compare formatted strings alone** to test `LocalDate`/`LocalDateTime` equality. Strings may differ in formatting or omit components; parse into the right type, validate, and compare using the API.

## 5. `Instant`: Equality and Ordering on the Timeline

**Instant** represents an absolute point in time on the UTC timeline at nanosecond precision under the `java.time` model.

~~~java
Instant first = Instant.parse("2025-01-01T01:00:00Z");
Instant second = Instant.ofEpochSecond(1735693200L);

boolean sameInstant = first.equals(second); // true
boolean sameOrdering = first.compareTo(second) == 0; // true
~~~

Here **1735693200 seconds** from the Unix epoch corresponds to **2025-01-01T01:00:00Z**. Both represent the same moment, so `equals` is true.

Use:

- **Instant.equals** when requiring the exact same position in time.
- **Instant.isBefore** and **Instant.isAfter** for before/after relationships.
- **Instant.compareTo** for sorting `Instant`s, such as `Collections.sort` or `TreeMap<Instant, ...>`.

**`Instant` does not store the original time zone name.** If service A sends the same event in UTC+07 and service B in UTC, normalizing to `Instant` identifies the same moment without comparing display strings.

### Precision Down to Nanoseconds

**Instant.equals** requires identical seconds and nanoseconds. Two moments differing by a single nanosecond are not equal. Do not truncate to milliseconds or compare strings unless business rules specify that precision. If logs or databases store only milliseconds, define an explicit rounding/truncation step before comparing.

## 6. `OffsetDateTime`: Same `Instant` Does Not Always Mean `equals`

**OffsetDateTime** stores both local date-time and **`ZoneOffset`**. Two objects can represent **the same `Instant`** yet have **different local fields and offsets**.

Example:

~~~java
Instant moment = Instant.parse("2025-01-01T01:00:00Z");

OffsetDateTime a = moment.atOffset(ZoneOffset.ofHours(7));
// 2025-01-01T08:00+07:00

OffsetDateTime b = moment.atOffset(ZoneOffset.UTC);
// 2025-01-01T01:00Z

boolean equality = a.equals(b); // false
boolean sameMoment = a.isEqual(b); // true
boolean sameInstant = a.toInstant().equals(b.toInstant()); // true
~~~

**`OffsetDateTime.equals`** checks the local date-time and offset representation. **`isEqual`** compares only the `Instant` position on the timeline. These are two different business questions:

- "Do two records have **the same local date/time and offset**?" — use `equals`.
- "Did two records occur at **the same absolute point in time**?" — use `isEqual` or compare `Instant`s.

### `compareTo` with `OffsetDateTime` Requires Special Attention

**`OffsetDateTime.compareTo`** compares the `Instant` first; if both values share the same `Instant`, it then compares local fields to remain **consistent with `equals`**.

~~~java
boolean zeroNaturalCompare = a.compareTo(b) == 0; // false

boolean zeroTimelineCompare =
        OffsetDateTime.timeLineOrder().compare(a, b) == 0; // true
~~~

**Do not infer that if `a.isEqual(b)` then `a.compareTo(b)==0`.** Especially when inserting `OffsetDateTime` into sorted collections, comparator choice determines whether two values count as the same key.

## 7. `ZonedDateTime`: Offset, Time Zone, and Same Point in Time

**ZonedDateTime** holds a local date-time, a **`ZoneId`** (such as `Asia/Ho_Chi_Minh`), and the offset determined by that zone's rules at that moment.

~~~java
Instant moment = Instant.parse("2025-01-01T01:00:00Z");

ZonedDateTime hoChiMinh = moment.atZone(
        ZoneId.of("Asia/Ho_Chi_Minh"));

ZonedDateTime utc = moment.atZone(ZoneOffset.UTC);

boolean sameValue = hoChiMinh.equals(utc); // false
boolean sameMoment = hoChiMinh.isEqual(utc); // true
boolean sameInstant = hoChiMinh.toInstant().equals(utc.toInstant()); // true
~~~

In this example, **the same `Instant`** is displayed in UTC+07 and UTC respectively. `ZonedDateTime`'s **equals** includes the date/time representation and zone information; it does not compare `Instant` alone. Preserve the original time zone when the application cares about local time rules for that location.

**`ZonedDateTime.withZoneSameInstant(otherZone)`** changes the display to another zone **while keeping the `Instant`**. If you want to compare events along the timeline, converting to `Instant` is clearest.

**`ZonedDateTime.compareTo`** can likewise use information beyond `Instant` when two values share the same moment, to stay consistent with `equals`. Therefore, **checking `compareTo == 0`** and **checking `isEqual`** are not equivalent when `ZoneId` differs.

### Same Local Time Might Not Be the Same `Instant`

Two values `"2025-01-01 08:00"` in UTC and UTC+07 are different `Instant`s. Attach the exact zone/offset before asking "which event happened first?".

### DST: Local Time Can Be Ambiguous

In regions with daylight saving time, a local time may not exist (**gap**) or may occur twice (**overlap**). Do not use **`LocalDateTime.equals`** to conclude "definitely the same event" without a zone/offset resolving the ambiguity. When converting `LocalDateTime` to `ZonedDateTime`, apply `ZoneRules`, offsets, and appropriate business policies.

## 8. Table for Choosing `equals`, `isEqual`, `compareTo`, and `Instant`

| Type | What `equals` checks | Ordering | How to compare "same absolute moment" |
| --- | --- | --- | --- |
| `LocalDate` | ISO calendar date | `compareTo`/`isBefore`/`isAfter`; `isEqual` uses epoch day with `ChronoLocalDate` | Cannot determine without time of day and zone |
| `LocalTime` | Hour–minute–second–nanosecond of day | `compareTo`/`isBefore`/`isAfter` | Cannot determine without date and zone |
| `LocalDateTime` | Local date and time | `compareTo`/`isBefore`/`isAfter` on local timeline | Convert to `Instant` with proper zone/offset first |
| `Instant` | Position on timeline | `compareTo`/`isBefore`/`isAfter` | `equals`/`isEqual` on `Instant` (`Instant` uses `equals`) |
| `OffsetDateTime` | Local date-time and offset | `compareTo` has local tie-breaker; `isBefore`/`isAfter` use `Instant` | `isEqual` or `toInstant().equals(...)` |
| `ZonedDateTime` | Local date-time, offset, and zone | `compareTo` has tie-breakers; `isBefore`/`isAfter` use `Instant` | `isEqual` or `toInstant().equals(...)` |
| `Duration` | Seconds and nanoseconds after internal normalization | `compareTo` | This is an **amount of time**, not an `Instant` |
| `Period` | ISO year–month–day tuple | Not used like `Instant`; inspect fields and `normalized()` | This is a **calendar span**, not an `Instant` |

**There is no single identical `isEqual` method across all types:** for example, **`LocalDate.isEqual(ChronoLocalDate)`** relies on epoch day, whereas **`ZonedDateTime.isEqual(...)`** relies on `Instant`. **`Instant`** itself uses `equals`/`compareTo`/`isBefore`/`isAfter`; it does not need a separate `isEqual` like `ZonedDateTime`.

When two values belong to **different types** such as `OffsetDateTime` and `ZonedDateTime`, do not arbitrarily call **`equals`** to test for the same moment; convert both to **`Instant`** when that is what you intend to compare.

## 9. `HashMap`, `HashSet`, and the `equals`/`hashCode` Contract

Many Java data structures rely on **equals** and **hashCode**, not reference identity, to detect duplicate keys or elements.

~~~java
LocalDate first = LocalDate.of(2025, 2, 1);
LocalDate second = LocalDate.parse("2025-02-01");

Set<LocalDate> dates = new HashSet<>();
dates.add(first);
dates.add(second);

System.out.println(dates.size()); // 1

Map<LocalDate, String> holidays = new HashMap<>();
holidays.put(first, "Holiday");
System.out.println(holidays.get(second)); // Holiday
~~~

Because **`LocalDate.equals`** confirms the same date and **`hashCode`** is compatible, `HashSet` treats the two dates as duplicates and `HashMap` retrieves the entry by key value despite distinct references.

### Do Not Use `IdentityHashMap` to Index Dates and Times

**IdentityHashMap** checks key duplication by **reference**, not `equals`. It is inappropriate when business logic requires two `LocalDate`s with the same date to act as the same key. Seeing it appear to work on a particular JDK due to caching does not establish a stable contract.

**System.identityHashCode(object)** is likewise not a business hash for a date. For stable value-based keys, use `LocalDate`/`Instant`/`YearMonth`... appropriately and `Map` implementations backed by `equals`.

### Map Keys Must Match Domain Semantics

- Daily holiday schedule: **LocalDate**.
- Events by timeline moment: **Instant**.
- Regional local schedule rules: may require **`LocalDateTime + ZoneId`**, or `ZonedDateTime` depending on contract.
- Protocol date/time table preserving offset: **OffsetDateTime** if original offset must be retained.

If two `OffsetDateTime`s represent the same `Instant` with different offsets, using them as keys in **`HashMap<OffsetDateTime,...>`** yields **two keys** under `equals`. If the domain wants one key per absolute point in time, normalize to **`Instant`** before inserting into the `Map`.

## 10. `TreeSet`/`TreeMap`: A Comparator Can Change Key Equivalence Semantics

**HashSet** uses `equals`/`hashCode`. **TreeSet** uses a comparator or natural ordering to determine order, while also treating two elements as equal if **`compare(a,b) == 0`**.

Consider two `OffsetDateTime`s representing the same `Instant` with different offsets:

~~~java
OffsetDateTime a = OffsetDateTime.parse(
        "2025-01-01T08:00+07:00");
OffsetDateTime b = OffsetDateTime.parse(
        "2025-01-01T01:00Z");

Set<OffsetDateTime> hash = new HashSet<>();
hash.add(a);
hash.add(b);
// hash.size() == 2 because a.equals(b) is false.

Set<OffsetDateTime> byTimeline =
        new TreeSet<>(OffsetDateTime.timeLineOrder());
byTimeline.add(a);
byTimeline.add(b);
// byTimeline.size() == 1 because comparator returns 0 on the same Instant.
~~~

**OffsetDateTime.timeLineOrder()** intentionally ignores local date-time and offset differences, comparing only the timeline. Thus `TreeSet` here behaves as a set of **absolute points in time**, not a set of **`OffsetDateTime`s distinguished by `equals`**.

This is a choice of **equivalence relation** for a sorted collection. The timeline comparator is inconsistent with `equals` when offsets differ on the same `Instant`; verify this is intentional before using `TreeSet`/`TreeMap`. If you need to keep **both original offsets**, use `OffsetDateTime`'s natural ordering or pick a different data structure.

**Easy-to-audit recommendation:** if your sole intent is deduplicating points in time, build a **`Set<Instant>`** instead of using a comparator that may behave surprisingly on `OffsetDateTime`. If you must preserve records and their original offsets, explicitly decide the representative key and how multiple records aggregate at one moment.

## 11. Immutability: `plusDays` Does Not Mutate the Old Date

~~~java
LocalDate oldDate = LocalDate.of(2025, 2, 1);
LocalDate nextDate = oldDate.plusDays(1);

System.out.println(oldDate);  // 2025-02-01
System.out.println(nextDate); // 2025-02-02
~~~

**plus**, **minus**, and **with** operations on `java.time` value types return a computed value without mutating the old instance's contents.

**Do not infer that every operation returns a new reference.** If the result equals the input value (e.g., adding 0 days), the implementation may return the same object. This is valid for value-based classes; use **`equals`** to test whether the result holds the same value.

Because it is immutable, a **LocalDate** can serve as a value-stable `Map` key. Unlike keys with mutable fields affecting `hashCode`, a `LocalDate`'s date never silently changes its hash when callers perform time operations on it.

**Safe sharing across threads** does not mean using `LocalDate` as a synchronization tool: immutability lets multiple threads read the same value safely, while monitor locks must be designed separately.

## 12. `Duration` and `Period`: Two Different Kinds of "Time Span"

**Duration** measures a time amount in seconds/nanoseconds on the timeline. **Period** represents a time amount in **calendar years, months, and days**. Both types are value-based, yet their **`equals`** have distinct semantics.

### `Duration`: Two Representations of 90 Minutes Hold the Same Value

~~~java
Duration a = Duration.ofMinutes(90);
Duration b = Duration.parse("PT1H30M");

System.out.println(a.equals(b)); // true
~~~

`Duration` stores the total amount normalized into seconds/nanoseconds components. Different construction forms do not create "two different durations" when the underlying amount is identical.

### `Period`: 12 Months Does Not `equals` One Year Before Normalization

~~~java
Period a = Period.ofYears(1);
Period b = Period.ofMonths(12);

System.out.println(a.equals(b)); // false
System.out.println(a.equals(b.normalized())); // true
~~~

**`Period.equals`** inspects the stored **years, months, days** tuple directly, without automatically converting months to years during comparison. **`normalized()`** adjusts the years/months components into canonical form; it cannot universally convert days into months because month lengths vary.

**Do not use `Period`/`Duration` comparisons in place of `Instant` comparisons.** A time span and a point in time are two different concepts.

## 13. The Same "One Day" Is Not Always the Same as "24 Hours" Across DST

When a time zone shifts for daylight saving time, adding **one calendar day** can preserve the wall-clock time while not equaling adding **24 elapsed hours**.

Standalone example with a fixed date in `Europe/Paris`:

~~~java
ZonedDateTime start = ZonedDateTime.of(
        2025, 3, 29, 12, 0, 0, 0,
        ZoneId.of("Europe/Paris"));

ZonedDateTime nextCalendarDay =
        start.plus(Period.ofDays(1));
ZonedDateTime after24Hours =
        start.plus(Duration.ofDays(1));

System.out.println(nextCalendarDay);
// 2025-03-30T12:00+02:00[Europe/Paris]

System.out.println(after24Hours);
// 2025-03-30T13:00+02:00[Europe/Paris]

System.out.println(nextCalendarDay.isEqual(after24Hours));
// false
~~~

March 30, 2025 in Paris has a spring DST shift. **`Period.ofDays(1)`** is a calendar step, whereas **`Duration.ofDays(1)`** always represents 24 hours in seconds; the results can point to different `Instant`s. This illustrates why you must clarify whether business semantics mean "the next day" or "exactly 24 hours later" before deciding if they are equal.

Time zone rules can be updated in the JDK's time zone database. For future times, rely on `ZoneId` and appropriately updated rules; do not hardcode that every local wall-clock day is 24 hours long.

## 14. `isEqual` Across Two Calendar Systems: Do Not Confuse with `equals`

Java provides **`ChronoLocalDate`** types for non-ISO calendar systems when an application genuinely needs to interact with local calendars. **LocalDate** is the ISO calendar; **JapaneseDate** is another calendar.

~~~java
LocalDate iso = LocalDate.of(2025, 3, 1);
JapaneseDate japanese = JapaneseDate.from(iso);

boolean sameEpochDay = iso.isEqual(japanese); // true
boolean sameObjectValue = iso.equals(japanese); // false

boolean sameTimelineDay =
        ChronoLocalDate.timeLineOrder()
                .compare(iso, japanese) == 0; // true
~~~

This snippet requires importing **java.time.LocalDate**, **java.time.chrono.JapaneseDate**, and **java.time.chrono.ChronoLocalDate**.

**`isEqual`** here compares **the same epoch day**, regardless of chronology. `LocalDate`'s **`equals`** requires the same ISO type/calendar semantics, so it differs from `JapaneseDate`. The comparator **`ChronoLocalDate.timeLineOrder`** intentionally ignores chronology to compare dates by timeline.

Use chronology APIs only when representing a user's calendar is required. For standard interchange data between systems, `java.time` documentation recommends preferring ISO types in **`java.time`** to avoid ambiguity. This example highlights the difference between **calendar value equality** and **same day on the timeline**, not a recommendation to mix calendars casually.

## 15. Why Not Use Value-Based Objects for `synchronized` or Identity Hash?

JDK **Value-based Classes** documentation warns that mechanisms relying on object identity may exhibit unpredictable behavior or change in future releases:

- **`synchronized(date)`**, **`date.wait()`**, **`date.notify()`**, and any monitor acquisition on a value-based instance itself;
- **`a == b`** when intending to test values rather than references;
- **`System.identityHashCode(date)`** to generate identifiers or business hashes;
- **`IdentityHashMap<LocalDate, ...>`** to deduplicate by date;
- Logic attaching long-lived identity or locks to a value-based instance that the runtime may replace or reuse.

**Do not use value-based instances as locks.** Two equal date values do not necessarily share a monitor; conversely, two unrelated parts of a program could unexpectedly receive the same instance. Either case breaks the contract of synchronizing "by date."

Proper pattern if a component needs to protect its own state:

~~~java
final class SchedulerState {
    private final Object lock = new Object();
    private LocalDate currentDate = LocalDate.of(2025, 1, 1);

    public void update(LocalDate next) {
        synchronized (lock) {
            currentDate = next;
        }
    }

    public LocalDate read() {
        synchronized (lock) {
            return currentDate;
        }
    }
}
~~~

This illustrative class compiles when importing **java.time.LocalDate**. **lock** is owned by the component, explicitly allocated, and never confused with a date-time value. **currentDate** is a reference to an immutable `LocalDate`; updating that reference is guarded by a dedicated monitor.

If multiple tasks must **coordinate by date key**, use a coordinator or concurrency primitive designed around ownership or stable identifiers, rather than locking directly on `LocalDate` objects. Using `synchronized` on value-based objects is discouraged even if a program appears to run on a current JDK.

## 16. An Exception to Remember: `Month` and `DayOfWeek` Are Enums

**Month** and **DayOfWeek** in `java.time` are **enum types**. Under Java language rules, each enum constant has a unique, stable identity within that enum type; **`==`** is valid and commonly used for enums:

~~~java
boolean sameMonth = Month.JANUARY == Month.of(1); // true

DayOfWeek day = DayOfWeek.MONDAY;
boolean monday = day == DayOfWeek.MONDAY; // true
~~~

**Do not extend this exception to `LocalDate`, `LocalTime`, `Instant`, `ZoneId`, or `OffsetDateTime`.** They are not enums simply because they reside in the same package.

### `Null` and `Objects.equals`

~~~java
LocalDate left = null;
LocalDate right = null;

boolean bothAbsent = Objects.equals(left, right); // true
boolean sameAsDate = Objects.equals(left, LocalDate.now()); // false
~~~

This is an **illustrative snippet** requiring importing **java.util.Objects**, and the `LocalDate.now()` line depends on runtime so it only illustrates boolean evaluation with null. **`Objects.equals(null,null)`** returns true, which differs from asking "are two valid dates equal?" when null data is an error. If the domain forbids null, validate inputs and fail fast instead of treating two missing values as the same date.

**`compareTo(null)`** typically throws `NullPointerException` for invalid arguments; **`equals(null)`** on value types returns false. Do not use `==` as a "null-safe" shortcut in value comparisons.

## 17. Standalone Java 17 Program with Deterministic Output

Create the file **DateTimeValueSemanticsDemo.java**:

~~~java
import java.time.*;
import java.util.*;

public class DateTimeValueSemanticsDemo {
    public static void main(String[] args) {
        LocalDate dateA = LocalDate.of(2025, 2, 1);
        LocalDate dateB = LocalDate.parse("2025-02-01");

        System.out.println("date equals: " + dateA.equals(dateB));
        System.out.println("date compareTo zero: "
                + (dateA.compareTo(dateB) == 0));

        Set<LocalDate> uniqueDates =
                new HashSet<>(Arrays.asList(dateA, dateB));
        System.out.println("unique dates: " + uniqueDates.size());

        Map<LocalDate, String> holidays = new HashMap<>();
        holidays.put(dateA, "Holiday");
        System.out.println("map lookup: " + holidays.get(dateB));

        LocalDate next = dateA.plusDays(1);
        System.out.println("original/next: " + dateA + " / " + next);
        System.out.println("isBefore: " + dateA.isBefore(next));

        Instant instant = Instant.parse("2025-01-01T01:00:00Z");
        OffsetDateTime offsetA =
                instant.atOffset(ZoneOffset.ofHours(7));
        OffsetDateTime offsetB =
                instant.atOffset(ZoneOffset.UTC);

        System.out.println("offset equals: " + offsetA.equals(offsetB));
        System.out.println("offset isEqual: " + offsetA.isEqual(offsetB));
        System.out.println("offset compareTo zero: "
                + (offsetA.compareTo(offsetB) == 0));
        System.out.println("timeline comparator zero: "
                + (OffsetDateTime.timeLineOrder()
                        .compare(offsetA, offsetB) == 0));

        Set<OffsetDateTime> defaultKeys =
                new HashSet<>(Arrays.asList(offsetA, offsetB));
        Set<OffsetDateTime> instantKeys =
                new TreeSet<>(OffsetDateTime.timeLineOrder());
        instantKeys.add(offsetA);
        instantKeys.add(offsetB);
        System.out.println("hash set size: " + defaultKeys.size());
        System.out.println("timeline set size: " + instantKeys.size());

        ZonedDateTime zonedA =
                instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
        ZonedDateTime zonedB = instant.atZone(ZoneOffset.UTC);

        System.out.println("zoned equals: " + zonedA.equals(zonedB));
        System.out.println("zoned isEqual: " + zonedA.isEqual(zonedB));
        System.out.println("zoned instant equals: "
                + zonedA.toInstant().equals(zonedB.toInstant()));

        LocalDateTime wallA =
                LocalDateTime.of(2025, 1, 1, 12, 0);
        LocalDateTime wallB =
                LocalDateTime.parse("2025-01-01T12:00");

        System.out.println("local fields equal: " + wallA.equals(wallB));

        Duration durationA = Duration.ofMinutes(90);
        Duration durationB = Duration.parse("PT1H30M");
        System.out.println("duration equals: "
                + durationA.equals(durationB));

        Period periodA = Period.ofYears(1);
        Period periodB = Period.ofMonths(12);
        System.out.println("period equals: " + periodA.equals(periodB));
        System.out.println("normalized period equals: "
                + periodA.equals(periodB.normalized()));

        Clock fixed = Clock.fixed(instant, ZoneOffset.UTC);
        System.out.println("fixed clock date: " + LocalDate.now(fixed));

        Object lock = new Object();
        synchronized (lock) {
            System.out.println("lock: separate Object");
        }
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac DateTimeValueSemanticsDemo.java
java DateTimeValueSemanticsDemo
~~~

**Executed and verified stdout:**

~~~text
date equals: true
date compareTo zero: true
unique dates: 1
map lookup: Holiday
original/next: 2025-02-01 / 2025-02-02
isBefore: true
offset equals: false
offset isEqual: true
offset compareTo zero: false
timeline comparator zero: true
hash set size: 2
timeline set size: 1
zoned equals: false
zoned isEqual: true
zoned instant equals: true
local fields equal: true
duration equals: true
period equals: false
normalized period equals: true
fixed clock date: 2025-01-01
lock: separate Object
~~~

All results use fixed data without reading the machine's real clock. **`Clock.fixed(...)`** enables testing operations relying on the current date at a deterministic reference without depending on the day tests execute. This is valuable in systems with date, deadline, or time zone rules.

**There is no print statement outputting `==` between two `LocalDate`s**, because the boolean result of reference comparison is not a business contract and is not recommended output for value-based classes.

## 18. Additional Program: Alternative Calendars and Daylight Saving Time

This standalone example illustrates two concepts: the same epoch day under two chronologies can be **`isEqual`** without being **`equals`**; and adding one calendar day differs from adding 24 hours across DST.

Create the file **ChronoDstDemo.java**:

~~~java
import java.time.*;
import java.time.chrono.*;

public class ChronoDstDemo {
    public static void main(String[] args) {
        LocalDate iso = LocalDate.of(2025, 3, 1);
        JapaneseDate jp = JapaneseDate.from(iso);

        System.out.println(
                "chrono equal timeline: " + iso.isEqual(jp));
        System.out.println(
                "chrono equals object: " + iso.equals(jp));
        System.out.println(
                "chrono timeline order zero: "
                + (ChronoLocalDate.timeLineOrder()
                        .compare(iso, jp) == 0));

        System.out.println(
                "enum month: " + (Month.JANUARY == Month.of(1)));

        ZonedDateTime start = ZonedDateTime.of(
                2025, 3, 29, 12, 0, 0, 0,
                ZoneId.of("Europe/Paris"));

        ZonedDateTime calendarDay =
                start.plus(Period.ofDays(1));
        ZonedDateTime elapsed24h =
                start.plus(Duration.ofDays(1));

        System.out.println("calendar day: " + calendarDay);
        System.out.println("elapsed 24h: " + elapsed24h);
        System.out.println("same instant: "
                + calendarDay.isEqual(elapsed24h));
    }
}
~~~

Run:

~~~bash
javac ChronoDstDemo.java
java ChronoDstDemo
~~~

Verified output:

~~~text
chrono equal timeline: true
chrono equals object: false
chrono timeline order zero: true
enum month: true
calendar day: 2025-03-30T12:00+02:00[Europe/Paris]
elapsed 24h: 2025-03-30T13:00+02:00[Europe/Paris]
same instant: false
~~~

**Note:** the DST example uses the JDK's time zone data at runtime. Time zone rules are data that can change by national legislation. For future times or environments with a different tzdb, test against the specific rule set of the deployed system.

## 19. Application Scenarios and Choosing Keys/Comparisons

### Scenario A — Storing Holidays, Birth Dates, and Closing Dates

The requirement is a calendar date, **not** a UTC point in time. Use **LocalDate** as the key and appropriate **equals/isBefore/isAfter**. Do not use midnight UTC to represent a local date if doing so could shift the date across zones.

### Scenario B — Event Data from Multiple Countries

Records may carry different offsets/time zones while referring to the same moment. Normalize them to **Instant** to sort by actual time or deduplicate. If you want to keep the original offset/time zone for display, store that representation attribute alongside the event data.

### Scenario C — Meetings at a Location

Store the event location's actual **ZoneId** and requested local time; DST rules may affect conversion to `Instant`. When comparing occurrence instants, extract the corresponding **Instant**. Equal local times do not suffice to prove two appointments occur simultaneously.

### Scenario D — Range-Based History Filters

If a backend filters timestamps, convert filter boundaries to `Instant` in the business zone. Compare using **Instant.isBefore/isAfter** or **compareTo** after defining inclusive/exclusive bounds. Do not compare formatted local time strings across zones as a proxy for chronological order.

### Scenario E — Data Structures and Concurrency

If you need a `Map` of events by point in time, choose **`Map<Instant,...>`**. If records sharing an `Instant` with different offsets must remain distinct, choose a composite key or `OffsetDateTime` per contract. When locking is required, use an **`Object` lock** owned by the component or a concurrency primitive; never lock on the date-time object itself.

## 20. Common Mistakes and Exercises

### Mistake 1 — Comparing two dates with `==`

~~~java
LocalDate a = LocalDate.parse("2025-02-01");
LocalDate b = LocalDate.of(2025, 2, 1);

// Incorrect in business semantics:
// boolean sameDay = a == b;

boolean sameDay = a.equals(b); // Correct.
~~~

**Explanation:** `==` checks identity, whereas `LocalDate` is a value-based class.

### Mistake 2 — Assuming same `Instant` means `equals` on `OffsetDateTime`

~~~java
OffsetDateTime a = OffsetDateTime.parse(
        "2025-01-01T08:00+07:00");
OffsetDateTime b = OffsetDateTime.parse(
        "2025-01-01T01:00Z");

// a.equals(b) == false
// a.isEqual(b) == true
~~~

**Explanation:** `equals` preserves local + offset representation; `isEqual` compares on the timeline.

### Mistake 3 — Using `LocalDateTime` to distinguish global simultaneity

**Insufficient information:** `LocalDateTime` carries no `ZoneId` or `ZoneOffset`. To compare on the timeline, determine the zone/offset first and convert to `Instant`.

### Mistake 4 — Using `IdentityHashMap` to group dates

**Answer:** do not use it. That map identifies keys by reference. Use `HashMap<LocalDate,...>` when the same date value should be one key; use `Map<Instant,...>` when the key is an absolute point in time.

### Mistake 5 — Synchronizing on a `LocalDate`

**Answer:** do not use **`synchronized(date)`** because value-based objects do not guarantee identity usable as a monitor as the application expects. Create a dedicated lock or choose another concurrency mechanism.

### Mistake 6 — Assuming `Period.ofMonths(12)` always `equals` `Period.ofYears(1)`

**Answer:** no. `Period` stores years/months/days as separate components; use **`normalized()`** if the goal is comparing canonicalized years/months and it fits the data domain.

### Mistake 7 — Assuming `TreeSet` always uses `equals` like `HashSet`

**Answer:** `TreeSet` uses a comparator or natural order to decide duplicate elements via `compare==0`. With **`OffsetDateTime.timeLineOrder`**, two representations of the same `Instant` are treated as equivalent and only one element is kept. `HashSet<OffsetDateTime>` uses `equals` and can keep both.

### Mistake 8 — Is using `==` wrong for every type in `java.time`?

**Answer:** distinguish them. For **Month** and **DayOfWeek**, which are enums, **`==`** is valid and follows the enum contract. For **LocalDate**, **Instant**, **OffsetDateTime**, and **ZonedDateTime**, do not use `==` to test value equality.

### Self-Test Exercises

1. Which method tests whether two `LocalDate`s from `parse`/`of` for the same date are equal?
2. For two `ZonedDateTime`s with the same `Instant` and different `ZoneId`s: does `equals` or `isEqual` test whether they share the same moment?
3. How do `HashSet<OffsetDateTime>` and `TreeSet<>(OffsetDateTime.timeLineOrder())` differ?
4. When should `LocalDate` be used instead of `Instant` as a record key?
5. Why is `synchronized` on a `LocalDate` not an appropriate lock?
6. When adding one day across DST, how can `Period` and `Duration` differ?

**Short answers:** (1) `equals`; (2) `isEqual` or comparing `toInstant`; (3) `equals` vs timeline comparator; (4) calendar dates vs point-in-time events; (5) value-based identity cannot be relied upon; (6) a calendar day preserves the same local time, whereas a 24-hour `Duration` keeps exact elapsed seconds.

## 21. Summary and Official Documentation

**Rules to remember:**

1. **`java.time` value-based objects are compared by value**, not identity. Do not rely on `==`, caching, identity hashes, or object monitors in business logic.
2. **`LocalDate`/`LocalTime`/`LocalDateTime`** describe local values; **`Instant`** is a timeline point; **`OffsetDateTime`/`ZonedDateTime`** include offset/zone representations.
3. **`equals` on `OffsetDateTime`/`ZonedDateTime` is not synonymous with `isEqual`**. Two records can share an `Instant` with different offsets/zones.
4. **`compareTo` on `OffsetDateTime`** has tie-breakers to stay consistent with `equals`; **`timeLineOrder`** cares only about `Instant`. Choosing the comparator changes duplicate-key semantics in `TreeSet`/`TreeMap`.
5. **`HashMap`/`HashSet` use `equals` and `hashCode`**. If you need keys by absolute moment, normalize to `Instant`.
6. **`Period` is calendar years/months/days**, whereas **`Duration`** is elapsed time in seconds; comparisons and additions across DST can differ.
7. **`Month`/`DayOfWeek` are enums**, so `==` works under the enum contract, unlike the date-time value classes.
8. **`Clock.fixed(...)`** supports date-time tests with deterministic output; avoid depending on the system clock when testing logic.
9. All core APIs in this lesson are Java 8+ and remain maintained in modern Java SE documentation.

**Applicable official Java documentation:**

- **Value-based Classes** — describes restrictions on identity, synchronization, identity hashing, and using `equals`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/doc-files/ValueBased.html
- **Package java.time** — model of `LocalDate`, `LocalTime`, `Instant`, `ZonedDateTime`, `Duration`, and `Period`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/package-summary.html
- **LocalDate** — `equals`, `isEqual` with `ChronoLocalDate`, `compareTo`, and `plusDays`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html
- **Instant** — `equals` and chronological ordering: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Instant.html
- **OffsetDateTime** — differences between `equals`, `isEqual`, `compareTo`, and `timeLineOrder`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/OffsetDateTime.html
- **ZonedDateTime** — storing `ZoneId`, DST handling, `equals`/`isEqual`, and converting preserving the same `Instant`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html
- **Duration** and **Period** — two span concepts and value comparisons: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Duration.html and https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Period.html
- **ChronoLocalDate** — comparing the same epoch day across multiple chronologies when genuinely needed: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/chrono/ChronoLocalDate.html

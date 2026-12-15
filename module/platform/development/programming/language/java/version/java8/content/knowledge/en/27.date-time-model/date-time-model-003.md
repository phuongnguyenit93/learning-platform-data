# Immutability and Multi-Threaded Sharing in the Java Date-Time Model

`java.time` is the standard date and time model introduced in **Java 8**. A core principle of primary date-time classes such as `LocalDate`, `LocalTime`, `LocalDateTime`, `Instant`, `OffsetDateTime`, and `ZonedDateTime` is **immutability**: once created, an object's state cannot be modified through calculation methods. Instead of mutating the original object, operations such as `plusDays`, `minusHours`, `withYear`, or `withZoneSameInstant` return a result representing the new value.

Because of that property, standard date-time objects can be **safely read and shared across multiple threads** without needing locks merely to protect their internal state. This is a crucial distinction between **using a date-time value** and **updating a variable or collection that holds a date-time value**: immutable values do not eliminate race conditions at the surrounding data-structure layer.

This lesson focuses on the meaning of immutability, thread-safety boundaries, using `DateTimeFormatter` and `Clock`, time zone handling, multi-threaded testing, and real-world design mistakes. All primary APIs covered remain **relevant in modern Java**; complete examples use only Java 8 APIs and can compile and run on **JDK 17+**.

## 1. What Is Immutability and Why Does It Help Concurrency?

A **mutable** object has state that can change after creation. If two threads read and write that state without proper synchronization, the result can be inconsistency, lost updates, or race conditions.

An **immutable** object is different:

1. It is created with a fixed value.
2. Public methods do not alter the internal state of an already-created object.
3. When a different value is needed, you receive **a result value** from a new call.
4. Two threads sharing a reference to that object do not contend over modifying **the date-time object itself**.

Example with dates:

~~~java
LocalDate original = LocalDate.of(2024, 2, 28);
LocalDate tomorrow = original.plusDays(1);

System.out.println(original); // 2024-02-28
System.out.println(tomorrow); // 2024-02-29
~~~

This is an illustrative snippet, requiring `import java.time.LocalDate;` when placed in a Java class. `2024` is a leap year; calling `plusDays(1)` produces the result `2024-02-29` **without modifying** `original`.

**Precision note:** the call is described as "returning an immutable value" rather than promising the JVM always allocates a distinct instance. When an operation does not change the value, the implementation may return the current object itself. Do not rely on `==` to tell "modified" from "unmodified"; use `equals` for value comparison.

## 2. Common Date-Time Classes and Their Contracts

| Class/API | Value represented | Immutable and thread-safe? | When to use |
| --- | --- | --- | --- |
| `LocalDate` | Date without time or time zone | Yes | Birth dates, calendar due dates |
| `LocalTime` | Time within a day, without date or time zone | Yes | Fixed opening hours on a local schedule |
| `LocalDateTime` | Date + time, **without offset/time zone** | Yes | Local-time appointments when the zone is stored/known separately |
| `Instant` | A point in time on the timeline | Yes | Event timestamps, record creation times |
| `OffsetDateTime` | Date-time with a fixed offset from UTC | Yes | Timestamps with an attached offset |
| `ZonedDateTime` | Date-time attached to a `ZoneId` and time zone rules | Yes | Meetings, regional time zones, DST |
| `ZoneId` / `ZoneOffset` | Region identifier / UTC offset | Yes in the standard API | Defining how local time is interpreted |
| `Duration` | Amount of time in seconds/nanos | Yes | Timeouts, durations measured on the timeline |
| `Period` | Amount of time in years/months/days | Yes | Adding calendar terms, year-month-day spans |
| `YearMonth` / `MonthDay` | Year-month / month-day | Yes | Reporting periods, anniversaries |
| `DateTimeFormatter` | Date-time parsing/formatting rules | Yes | A single formatter reused across multiple threads |

The core classes of `java.time` are designed to be immutable and thread-safe. However, **do not generalize** that guarantee to **every user-defined implementation** of extension interfaces such as `Temporal`, `TemporalAdjuster`, and `TemporalQuery`, to a custom `Clock` that violates its contract, or to arbitrary custom data structures containing them.

In particular, `LocalDateTime` **contains no time zone**. Its immutability does not eliminate the question "09:00 where?". When an absolute point in time is needed, use `Instant` or combine the local date-time with an appropriate `ZoneId`/`ZoneOffset` per business rules.

## 3. `plus`, `minus`, and `with` Do Not Mutate the Old Object

### 3.1. `plus` and `minus`

~~~java
LocalDate start = LocalDate.of(2024, 2, 28);

LocalDate nextDay = start.plusDays(1);
LocalDate previousMonth = start.minusMonths(1);

// start = 2024-02-28
// nextDay = 2024-02-29
// previousMonth = 2024-01-28
~~~

`start` remains unchanged. Methods named `plus...` or `minus...` return a corresponding new value (semantically), rather than performing an "in-place addition" on the original object.

With `LocalDateTime`:

~~~java
LocalDateTime atNight =
    LocalDateTime.of(2024, 2, 28, 23, 30);

LocalDateTime afterTwoHours = atNight.plusHours(2);

// atNight = 2024-02-28T23:30
// afterTwoHours = 2024-02-29T01:30
~~~

This operation on `LocalDateTime` performs arithmetic strictly **by local date-time**, without considering daylight saving rules because the object has no zone.

### 3.2. `with` Replaces a Field in the Returned Value

~~~java
LocalDate date = LocalDate.of(2024, 2, 28);
LocalDate firstOfMonth = date.withDayOfMonth(1);

// date = 2024-02-28
// firstOfMonth = 2024-02-01
~~~

Operations `withYear`, `withMonth`, `withDayOfMonth`, and `with(TemporalAdjuster)` produce an adjusted date-time **without modifying the original instance**.

### 3.3. Common Mistake: Forgetting to Assign the Result

~~~java
LocalDate dueDate = LocalDate.of(2024, 2, 28);

dueDate.plusDays(7); // Result is discarded.

// dueDate is STILL 2024-02-28.
~~~

You must reassign the variable:

~~~java
dueDate = dueDate.plusDays(7);
// dueDate is 2024-03-06.
~~~

Here the **reference variable** `dueDate` changes to point to the new value; the original `LocalDate` object **is not modified**. This is the clearest example distinguishing an **immutable object** from a **reassignable variable**.

## 4. Immutability Does Not Mean Everything Around It Is Thread-Safe

### 4.1. A Reference Variable Can Still Be Mutated From Multiple Threads

~~~java
// Anti-example — do not use as a shared day counter.
private LocalDate current = LocalDate.of(2024, 1, 1);

void advanceOneDay() {
    current = current.plusDays(1);
}
~~~

This snippet illustrates only part of a class. Even though `LocalDate` is immutable, the sequence **read `current` → compute next day → assign `current`** is not an atomic operation on the shared variable. Two threads can read the same old date, both compute the next day, and overwrite each other; one increment is lost.

Even adding `volatile` to the variable only gives reads/writes of the reference proper visibility rules; it **does not make read-compute-write atomic**.

When you genuinely need concurrent updates to a single date-time value, consider `AtomicReference<LocalDate>`:

~~~java
AtomicReference<LocalDate> current =
    new AtomicReference<>(LocalDate.of(2024, 1, 1));

current.updateAndGet(day -> day.plusDays(1));
~~~

This snippet requires `import java.util.concurrent.atomic.AtomicReference;`. `updateAndGet` performs an atomic update loop by contract and may invoke the function **multiple times under contention**; the function must have **no side effects**. `day -> day.plusDays(1)` is a pure transformation on an immutable value and is therefore appropriate.

### 4.2. An `ArrayList` Containing `LocalDate` Is Still Mutable

~~~java
List<LocalDate> dates = new ArrayList<>();

// Anti-example: multiple threads calling add concurrently:
dates.add(LocalDate.of(2024, 1, 1));
~~~

The `LocalDate` elements are safe to share, yet `ArrayList.add` on **the same list** does not magically become thread-safe. If you need concurrent collection, use an appropriate collector/queue or synchronization rather than inferring safety from the element type.

In a Parallel Stream, a clearer expression is:

~~~java
List<LocalDate> dates = IntStream.range(0, 100)
    .parallel()
    .mapToObj(i -> LocalDate.of(2024, 1, 1).plusDays(i))
    .collect(Collectors.toList());
~~~

This is an illustrative snippet; it requires imports for `List`, `LocalDate`, `IntStream`, and `Collectors`. `collect` is executed by the framework under the reducer contract; it is **not** because an arbitrary shared `ArrayList` can tolerate concurrent `add` calls. With an ordered `IntStream.range` source, `Collectors.toList` preserves encounter order, though the exact runtime type or mutability of the returned `List` is not guaranteed by the API.

### 4.3. Mutable State Inside a Business Object

~~~java
final class Schedule {
    final LocalDate eventDay;
    final List<String> attendees;

    Schedule(LocalDate eventDay, List<String> attendees) {
        this.eventDay = eventDay;
        this.attendees = attendees;
    }
}
~~~

The snippet above does not create an immutable `Schedule` because `attendees` can be modified externally or via the reference held inside the object, even though `eventDay` is immutable. To make a `Schedule` value genuinely lower-risk, you must perform defensive copying / avoid exposing mutable references, or use an appropriate immutable collection class with a clear ownership contract.

In Java 8 you can use `Collections.unmodifiableList(new ArrayList<>(attendees))` to prevent modification through the exposed view and detach from the source list, while noting that if **elements inside the list are mutable**, copying only the list is a *shallow copy*. The immutability of `java.time` solves only the date-time data portion.

## 5. `DateTimeFormatter`: A Formatter Shared Across Multiple Threads

`DateTimeFormatter` in `java.time.format` is **immutable and thread-safe**. You can create a formatter once and reuse it across many requests/workers, even when multiple threads parse/format concurrently:

~~~java
private static final DateTimeFormatter FORMATTER =
    DateTimeFormatter.ofPattern("uuuu-MM-dd");
~~~

This is a member of a Java class; it requires importing `java.time.format.DateTimeFormatter`. For year-month-day strings, using `uuuu` (proleptic year) is generally more convenient than `yyyy` when choosing `STRICT` parsing; `yyyy` is year-of-era and can cause surprises if not paired with an era or appropriate resolver rules.

~~~java
LocalDate date = LocalDate.of(2024, 2, 29);

String text = FORMATTER.format(date);
// "2024-02-29"

LocalDate parsed = LocalDate.parse(text, FORMATTER);
// LocalDate with the same value 2024-02-29
~~~

The formatter only reads its immutable configuration and the date to format/parse; it does not keep any shared mutable counter or parse state across calls.

### 5.1. `with...` Methods Also Return a New Formatter

~~~java
DateTimeFormatter base =
    DateTimeFormatter.ofPattern("uuuu-MM-dd");

DateTimeFormatter strict =
    base.withResolverStyle(ResolverStyle.STRICT);
~~~

`base` is unchanged. `strict` represents a formatter with different parsing rules, so if you want to use the new configuration you must **capture the returned value**.

Similarly, `withLocale`, `withZone`, `withChronology`, and `withDecimalStyle` do not mutate the original formatter. This lets an application define a base configuration and derive needed variants without altering formatting results for other threads holding the old reference.

### 5.2. `DateTimeFormatterBuilder` Does Not Share the Same Contract

**`DateTimeFormatterBuilder` is a mutable builder**, designed to be configured on a single thread before producing a formatter:

~~~java
DateTimeFormatter formatter =
    new DateTimeFormatterBuilder()
        .appendPattern("uuuu-MM-dd")
        .toFormatter();
~~~

This is an illustrative snippet; it requires importing `DateTimeFormatterBuilder` and `DateTimeFormatter`. Once `toFormatter()` returns an immutable `DateTimeFormatter`, that formatter can be shared. Do not share **the same builder while it is being mutated concurrently** and assume "because it is in `java.time`, every object is immutable."

**Clear distinction:**

| Object | Share concurrently for parsing/formatting? | Notes |
| --- | --- | --- |
| `DateTimeFormatter` | Yes | Immutable/thread-safe, can be `static final` |
| `DateTimeFormatterBuilder` | Should not be shared while configuring | Mutable builder used on one thread |
| `LocalDate`, `Instant`, `ZonedDateTime` | Yes | Immutable, operations return new values |
| Mutable `List<LocalDate>` | Not automatically safe for concurrent updates | Needs an appropriate collector/synchronized container |
| `AtomicReference<LocalDate>` | Guarantees safe reference updates | Update function may retry, so keep it pure |

### 5.3. Do Not Teach Legacy Mutable Formatters as the Default Strategy

Mutable date-time formatting classes from the legacy API do not have the same concurrent sharing contract as `DateTimeFormatter`. For new code, use `DateTimeFormatter` from `java.time` and keep it for reuse; there is no need to allocate a new formatter per call, nor to wrap every `format` call in a global lock just to protect an immutable formatter.

When working with systems that have legacy APIs, convert at the **integration boundary**, rather than letting mutable types leak deep into the date-time domain model when a modern alternative fits.

## 6. Using `Clock` to Decouple the Current Instant from the System

Immutable values are one thing; **values obtained from "now"** are another. `LocalDate.now()` or `Instant.now()` queries the clock at invocation time, so two threads calling at different moments will not necessarily receive the same result. That is **not a race condition caused by the date-time object**, but rather real time advancing.

`Clock` (Java 8+) is an abstraction providing a time source and time zone. Instead of scattering zero-argument `now()` calls throughout business logic, you can inject `Clock`:

~~~java
Clock clock = Clock.systemUTC();

Instant recordedAt = Instant.now(clock);
~~~

This is an illustrative snippet; it requires importing `Clock` and `Instant`. `Clock.systemUTC()` creates a standard thread-safe clock, though `Instant.now(clock)` returns **changing real time**, not a single constant value for the entire application lifecycle.

### 6.1. `Clock.fixed` for Reproducible Testing

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2024-02-28T16:30:00Z"),
    ZoneId.of("Asia/Ho_Chi_Minh")
);

LocalDate today = LocalDate.now(fixed);
// 2024-02-28

ZonedDateTime nowInZone = ZonedDateTime.now(fixed);
// 2024-02-28T23:30+07:00[Asia/Ho_Chi_Minh]
~~~

`Clock.fixed` returns a standard immutable, thread-safe clock that always supplies the same `Instant`. Useful for unit tests across year boundaries, day boundaries, payment deadlines, age calculation, or cut-off rules. A fixed clock is not a real-time clock—do not use it for production timestamps unless that exact behavior is required.

### 6.2. A Custom `Clock` Must Uphold the Thread-Safe Contract

`Clock` is an abstract class; not every developer-created subclass is automatically safe. The API requires implementations to be thread-safe; if you write a custom `Clock` backed by a mutable counter or external source, you must ensure proper synchronization, data visibility, and error policies.

A thread-safe `Clock` also does not guarantee that **two consecutive `now` calls return the same result**; when you want a consistent timestamp throughout a business operation, **capture a single `Instant`** at the start of the task and pass it to the functions that need it:

~~~java
Instant requestTime = clock.instant();
// Pass requestTime to subsequent steps instead of calling clock.instant() repeatedly.
~~~

This snippet assumes a `clock` variable is already provided. Each `Instant` is immutable and can be safely shared for reading across processing steps.

## 7. Time Zones Do Not Break Immutability, but Require Correct Semantics

### 7.1. `LocalDateTime` Is Not an Absolute Point in Time

~~~java
LocalDateTime meeting =
    LocalDateTime.of(2024, 2, 28, 23, 30);

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime zoned = meeting.atZone(zone);
Instant instant = zoned.toInstant();
// instant = 2024-02-28T16:30:00Z
~~~

The same `LocalDateTime` paired with a **different zone** can represent a **different Instant**. Immutability prevents the object from being mutated while read, rather than **supplying a missing zone automatically**. For data exchanged between services, you generally need to store `Instant` or a representation carrying sufficient offset/zone per contract.

### 7.2. Changing Zones: Preserve the Instant or Preserve Local Time?

Two methods on `ZonedDateTime` have distinct meanings:

~~~java
ZonedDateTime hcm =
    ZonedDateTime.of(
        2024, 2, 28, 23, 30, 0, 0,
        ZoneId.of("Asia/Ho_Chi_Minh")
    );

ZonedDateTime utcSameInstant =
    hcm.withZoneSameInstant(ZoneOffset.UTC);

ZonedDateTime utcSameLocal =
    hcm.withZoneSameLocal(ZoneOffset.UTC);
~~~

- `withZoneSameInstant`: keeps the exact **absolute instant**, changing the local date-time representation.
- `withZoneSameLocal`: attempts to keep **local wall-clock time**, resulting in a different `Instant` if the zone/offset changes.
- Both return a new immutable value (semantically); `hcm` is not modified.

For real-time events, converting the display time zone usually requires **same instant**, not same local. When creating an appointment at a fixed local time, semantics may differ; choose the representation according to the domain.

### 7.3. Daylight Saving Time (DST) and Region Rules

A `ZoneId` such as `Europe/Paris` carries DST rules; during clock shifts there can be a **gap** (nonexistent local time) or an **overlap** (a time occurring twice). `ZonedDateTime` is immutable, yet `plusDays(1)` on the local calendar and `plusHours(24)` on the timeline may **yield different results** across DST.

~~~java
ZoneId paris = ZoneId.of("Europe/Paris");
ZonedDateTime start =
    ZonedDateTime.of(2024, 3, 30, 12, 0, 0, 0, paris);

ZonedDateTime nextCalendarDay = start.plusDays(1);
ZonedDateTime after24Hours = start.plusHours(24);
~~~

This is illustrative code; do not assume "one calendar day" always equals "24 actual hours" in every region. When scheduling by local calendar, use date arithmetic; when measuring exact elapsed time, use `Instant` and `Duration`/appropriate time units.

**Note on time zone data updates:** an immutable `ZoneId` object does not mean every country's time zone rules are frozen forever. The JDK's zone rules / tzdb database can be updated between releases or deployments. Do not hardcode an offset `+01:00` in place of a region like `Europe/Paris` if business logic depends on future regional rules.

## 8. `Duration` and `Period` Are Also Immutable Values

`Duration` represents an amount of time in seconds/nanoseconds, generally useful for elapsed time, timeouts, and timeline arithmetic:

~~~java
Duration timeout = Duration.ofMinutes(30);
Duration longer = timeout.plusMinutes(15);

// timeout = PT30M
// longer = PT45M
~~~

`Period` represents an amount in **years, months, days**, suitable for calendar dates:

~~~java
Period term = Period.ofMonths(1);
Period nextTerm = term.plusDays(5);

// term = P1M
// nextTerm = P1M5D
~~~

Both are immutable; method calls alter the **returned value** rather than mutating the instance. Do not assume `Period.ofMonths(1)` always corresponds to a fixed number of seconds, since month lengths depend on the calendar; likewise, one calendar day in `ZonedDateTime` may not equal 24 actual hours across DST.

In multi-threaded systems, you can use a constant `static final Duration TIMEOUT = Duration.ofSeconds(30);` without locking to protect `Duration` itself. However, a `remainingTime` variable whose reference is updated by multiple threads must be synchronized if the program depends on consistent state.

## 9. Complete Java Example: Immutability, Shared Formatter, Fixed Clock, and Multi-Threading

Save all of the following code as **`ImmutableDateTimeThreadsDemo.java`**. The code uses only Java 8 APIs and can compile and run on JDK 17+ with no external libraries.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.Period;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicReference;

public class ImmutableDateTimeThreadsDemo {
    private static final LocalDate BASE =
            LocalDate.of(2024, 2, 28);

    private static final DateTimeFormatter SHARED_FORMATTER =
            DateTimeFormatter.ofPattern(
                    "uuuu-MM-dd", Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    private static final int WORKERS = 4;
    private static final int PER_WORKER = 500;

    public static void main(String[] args) throws Exception {
        LocalDate nextDay = BASE.plusDays(1);
        LocalDate firstOfMonth = BASE.withDayOfMonth(1);

        System.out.println("original=" + BASE);
        System.out.println("nextDay=" + nextDay);
        System.out.println("stillOriginal=" + BASE);
        System.out.println("firstOfMonth=" + firstOfMonth);

        LocalDate sameValue = LocalDate.of(2024, 2, 28);
        System.out.println("equalByValue="
                + BASE.equals(sameValue));

        LocalDateTime local =
                LocalDateTime.of(2024, 2, 28, 23, 30);
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

        Instant instant = local.atZone(zone).toInstant();
        Clock fixed = Clock.fixed(instant, zone);
        ZonedDateTime zoned = ZonedDateTime.now(fixed);

        System.out.println("instant=" + instant);
        System.out.println("clockToday=" + LocalDate.now(fixed));
        System.out.println("zoned=" + zoned);
        System.out.println("sameInstantUTC="
                + zoned.withZoneSameInstant(
                    ZoneOffset.UTC).toInstant().equals(instant));

        DateTimeFormatter dateTimeView =
                DateTimeFormatter.ofPattern(
                        "uuuu-MM-dd HH:mm", Locale.ROOT)
                        .withZone(zone);
        System.out.println("formatted="
                + dateTimeView.format(instant));

        Duration halfHour = Duration.ofMinutes(30);
        System.out.println("duration="
                + halfHour.plusMinutes(15));
        Period month = Period.ofMonths(1);
        System.out.println("period=" + month.plusDays(5));

        AtomicReference<LocalDate> sharedRef =
                new AtomicReference<>(BASE);
        sharedRef.updateAndGet(d -> d.plusDays(1));
        sharedRef.updateAndGet(d -> d.plusDays(1));
        System.out.println("atomicDate=" + sharedRef.get());
        System.out.println("baseStill=" + BASE);

        ExecutorService pool =
                Executors.newFixedThreadPool(WORKERS);
        List<Future<Integer>> futures = new ArrayList<>();

        try {
            for (int worker = 0; worker < WORKERS; worker++) {
                futures.add(pool.submit(() -> {
                    int verified = 0;
                    for (int i = 0; i < PER_WORKER; i++) {
                        LocalDate d = BASE.plusDays(i % 20);
                        String text = SHARED_FORMATTER.format(d);
                        LocalDate parsed =
                                LocalDate.parse(text, SHARED_FORMATTER);

                        if (!d.equals(parsed)) {
                            throw new AssertionError(
                                "Date round trip failed");
                        }
                        verified++;
                    }
                    return verified;
                }));
            }

            int totalVerified = 0;
            for (Future<Integer> future : futures) {
                totalVerified += future.get();
            }
            System.out.println("parallelRoundTrips="
                    + totalVerified);
        } finally {
            pool.shutdown();
        }

        System.out.println("sharedBaseAfter=" + BASE);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ImmutableDateTimeThreadsDemo.java
java ImmutableDateTimeThreadsDemo
~~~

**Expected output (stable, independent of worker execution order):**

~~~text
original=2024-02-28
nextDay=2024-02-29
stillOriginal=2024-02-28
firstOfMonth=2024-02-01
equalByValue=true
instant=2024-02-28T16:30:00Z
clockToday=2024-02-28
zoned=2024-02-28T23:30+07:00[Asia/Ho_Chi_Minh]
sameInstantUTC=true
formatted=2024-02-28 23:30
duration=PT45M
period=P1M5D
atomicDate=2024-03-01
baseStill=2024-02-28
parallelRoundTrips=2000
sharedBaseAfter=2024-02-28
~~~

### Why Is This Example Concurrent-Safe?

1. `BASE` is an immutable `LocalDate`. Workers concurrently read `BASE` and call `plusDays` to create the dates to process; no thread modifies `BASE`.
2. `SHARED_FORMATTER` is an immutable `DateTimeFormatter` configured once. Workers concurrently call `format` and `parse` on that formatter without `synchronized`.
3. Each worker has its own local variables `d`, `text`, `parsed`, and `verified`. There is no shared result `ArrayList` with multiple workers calling `add` directly.
4. `Future.get()` is called after tasks finish or blocks until completion; any task failure is propagated to the caller rather than ignored.
5. `WORKERS=4`, `PER_WORKER=500`, resulting in **2,000 checks**. Worker completion order does not affect the sum.
6. `AtomicReference<LocalDate>` demonstrates safely updating a **reference**. The function `d -> d.plusDays(1)` has no side effects, so it remains safe even if the callback is retried under contention. Two increments from `2024-02-28` advance the result to `2024-03-01` (2024 has Feb 29), while `BASE` stays unchanged.
7. `Clock.fixed` removes dependency on real time, so zone calculations and time display are unaffected by the host machine's clock.
8. The code prints results only once required data is ready; there is no interleaved logging from multiple workers, keeping stdout reproducible.

### What Does the Example Not Prove?

The program demonstrates one valid use of the API according to contract with easily verifiable output. It is **not** a benchmark of `DateTimeFormatter` against other formatters; it does not conclude that parallel execution is faster just from running multiple workers; nor does it prove the rest of an application is thread-safe if mutable objects surround the date-time values.

## 10. Better Ways to Share Values Between Threads

### 10.1. Immutable Constants at Class Level

~~~java
private static final ZoneId BUSINESS_ZONE =
    ZoneId.of("Asia/Ho_Chi_Minh");

private static final DateTimeFormatter DATE_FORMAT =
    DateTimeFormatter.ofPattern("uuuu-MM-dd");
~~~

This is an illustrative snippet, requiring imports `ZoneId` and `DateTimeFormatter`. With the standard API, both objects are immutable and can be reused across workers without allocating copies per request.

Using `static final` keeps **the reference from being reassigned**, though the `final` keyword itself **does not make an arbitrary mutable object thread-safe**. The safety in this example comes from the **class's contract** combined with proper field publication, not from the keyword alone.

### 10.2. Passing Values Instead of Passing Mutable "Current State"

~~~java
LocalDate calculateDueDate(
        LocalDate createdOn,
        Period paymentTerm) {

    return createdOn.plus(paymentTerm);
}
~~~

This is an illustrative method inside a Java class. With both `createdOn` and `paymentTerm` immutable, the method is easy to test: same inputs → same output, barring exceptional out-of-contract errors. No shared mutable date-time state needs updating inside the method.

If a workflow needs a common reference timestamp, capture `Instant snapshot = clock.instant()` at the start of the workflow and pass `snapshot` to each step instead of calling `now()` repeatedly.

### 10.3. Maps, Caches, and Schedule State Still Need Concurrency Design

~~~java
ConcurrentMap<String, LocalDate> deadlines =
    new ConcurrentHashMap<>();

deadlines.compute(
    "invoice-7",
    (id, oldDate) -> oldDate == null
        ? LocalDate.of(2024, 2, 28)
        : oldDate.plusDays(1)
);
~~~

This is an illustrative snippet, requiring imports `ConcurrentMap` and `ConcurrentHashMap`. `LocalDate` guarantees a published value cannot be mutated internally; `ConcurrentHashMap.compute` provides per-key updates with the implementation's concurrency guarantees. Do not use a `get` followed by a `put` to update a shared deadline and assume no updates can be lost.

A multi-key update **does not** become transactional merely because each value is immutable or the map is concurrent. Cross-key invariants still require separate coordination.

## 11. Limitations to Understand So Immutability Is Not Misapplied

### 11.1. Immutable Does Not Mean Same Reference

~~~java
LocalDate a = LocalDate.of(2024, 2, 28);
LocalDate b = LocalDate.parse("2024-02-28");

boolean sameValue = a.equals(b);  // true
~~~

Do not check `a == b` to assert "two dates are equal". Many `java.time` types are **value-based classes**: applications should treat equal-valued instances as semantically interchangeable; do not use reference identity or `synchronized(dateTimeObject)` as a synchronization lock.

### 11.2. Immutable Does Not Mean Inputs Are Always Valid

~~~java
// LocalDate.of(2023, 2, 29); // DateTimeException
~~~

When creating an invalid calendar date-time, Java may throw `DateTimeException`. When parsing text that fails format or resolver rules, `DateTimeParseException` may occur. Immutability does not replace input validation, time zone selection, or source data verification.

### 11.3. Immutable Does Not Mean Results Are Environment-Independent

`LocalDate.now()` depends on the clock and default zone; `ZonedDateTime.of(...)` can depend on region data, especially in DST zones. An already-created object remains immutable, yet two **new value creations** in different environments or tzdb versions may not produce the same instant if underlying rules differ. Fix `Clock`, `ZoneId`, and input conditions when reproducible tests are needed.

### 11.4. Immutability Does Not Solve the Entire Business Workflow

If an order has an immutable `LocalDate` deadline while multiple threads simultaneously update an `Order.deadline` field, a race condition still exists on the **field reference**. If a list holding millions of date-time objects is inserted into or removed from concurrently without synchronization, the list remains unsafe. If a task both writes to a database and updates a cache, `Instant` offers no magical atomicity.

Distinguish the layers: immutable **values** → atomically updated **references/collections** where needed → cross-service **workflows** with their own transactions and idempotency contracts.

### 11.5. Do Not Assume the Same Guarantee for Custom Implementations

Interfaces such as `TemporalAccessor`, `TemporalAdjuster`, and `TemporalQuery` allow custom extensions. A custom lambda or class holding mutable state may be unsafe even when passed to a `java.time` API. When writing custom callbacks/adjusters, apply statelessness or appropriate synchronization; do not infer that "having the word Temporal" makes all logic thread-safe.

## 12. Common Pitfalls and How to Avoid Them

1. **Calling `date.plusDays(1)` without using the result.** The object does not mutate itself; store the new value.
2. **Using `==` to compare date-times.** Use `equals` for value equality, or `isBefore`/`isAfter` for appropriate temporal ordering.
3. **Thinking `final LocalDate` is mutable unless marked `final`.** In reality `LocalDate` itself is immutable; `final` only restricts reassigning the variable, not the entire thread-safety story.
4. **Updating `sharedDate = sharedDate.plusDays(1)` from multiple threads.** Updates can be lost; use `AtomicReference.updateAndGet`, locking, or a design that avoids shared mutable references.
5. **Letting multiple threads add to the same `ArrayList<LocalDate>`.** Immutable elements do not protect the list; use an appropriate collector or container.
6. **Sharing a mutable `DateTimeFormatterBuilder` as a formatter.** The builder is for single-threaded configuration; share the resulting `DateTimeFormatter` instead.
7. **Creating a new formatter on every call out of concurrency fear.** `DateTimeFormatter` is immutable/thread-safe; a single shared instance can be reused when configuration does not change.
8. **Assuming `LocalDateTime` contains a time zone.** It has no zone; specify a `ZoneId` or use `Instant`/`OffsetDateTime`/`ZonedDateTime` appropriately.
9. **Equating one day with 24 actual hours everywhere.** DST can cause calendar arithmetic and elapsed-time arithmetic to diverge.
10. **Assuming two calls to `now()` must return the same value.** Real time advances; use a single `Instant` snapshot or `Clock.fixed` when needed.
11. **Using a callback with side effects inside `AtomicReference.updateAndGet`.** The callback may be retried under contention; keep it a pure transformation.
12. **Believing every object in the package or `Temporal` interface is immutable.** Distinguish standard classes, mutable builders, and application-defined extensions.
13. **Using `synchronized(date)` as an identity lock.** Avoid locking on value-based objects; use a dedicated lock if business logic requires locking.
14. **Mistaking `Clock.fixed` for a running production clock.** It is intentionally a fixed-time tool, normally used for testing.
15. **Ignoring time zone data updates.** Regional date-times must follow current region rules; do not hardcode an offset for all future times.

## 13. Checklist Before Sharing Date-Times Across Threads

- Is the value a standard immutable `java.time` class or a custom object with mutable state?
- Has the result of `plus/with/minus` been **assigned** in the right place?
- Do **reference fields, Maps, or Lists** holding those values need protection under concurrent updates?
- Does an update function have external side effects? If retried, are those side effects safe/idempotent?
- Is the shared formatter a `DateTimeFormatter` or an unfinished mutable builder?
- Have you distinguished **zoneless `LocalDateTime`** from an absolute **`Instant`**?
- When converting time zones, does the domain require keeping **same instant** or **same local time**?
- For `ZonedDateTime`, have DST gaps/overlaps and tzdb been considered when computing future schedules?
- Do you need a consistent reference timestamp across a request? If so, obtain one `Instant` from `Clock` and pass it along.
- Do unit tests use `Clock.fixed`, fixed zones, and controlled inputs for reproducibility?
- Have you avoided `==`, `synchronized(value-based-date)`, and assumptions about identity/caching?
- Have you tested concurrency on the surrounding state (map/list/reference), not merely the immutable values themselves?

**Summary:** Standard `java.time` date-time values and `DateTimeFormatter` are **immutable and thread-safe** because they are not mutable state containers modified in place. You can share them across threads for reading, computation, and formatting. However, the safety of **reassigned references, mutable collections, callbacks, custom clocks, and workflows** must still be designed explicitly. Choosing the right representation (`Instant` vs `LocalDateTime`), handling time zones/DST, and using `Clock` for stable tests remain valuable habits in modern Java.

## Official Documentation

- [Oracle Java SE 25 — java.time package: core immutable, thread-safe date-time classes](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/package-summary.html)
- [Oracle Java SE 25 — LocalDate: immutability, plus/with, and value semantics](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html)
- [Oracle Java SE 25 — LocalDateTime: contains no time zone](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDateTime.html)
- [Oracle Java SE 25 — ZonedDateTime: zone/DST, same instant and local time](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html)
- [Oracle Java SE 25 — DateTimeFormatter: immutable and thread-safe](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Oracle Java SE 25 — DateTimeFormatterBuilder: mutable builder for a single thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html)
- [Oracle Java SE 25 — Clock: injection, fixed clock, thread-safe contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Clock.html)
- [Oracle Java SE 25 — ZoneRules and DST gap/overlap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/zone/ZoneRules.html)

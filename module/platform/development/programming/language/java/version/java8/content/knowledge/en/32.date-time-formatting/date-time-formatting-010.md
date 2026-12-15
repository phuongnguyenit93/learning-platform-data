# Reusing Immutable `DateTimeFormatter` Across Multiple Threads in Java

`DateTimeFormatter`, in `java.time.format`, is the date-time formatting and parsing class introduced in **Java 8**. Unlike formatters whose configuration changes during use, **`DateTimeFormatter` is immutable and thread-safe** by Java's official contract: you can create a formatter once and have multiple requests or threads concurrently call `format` and `parse` on that exact instance **without locking** to protect the formatter.

~~~java
private static final DateTimeFormatter API_TIMESTAMP =
    DateTimeFormatter.ISO_OFFSET_DATE_TIME;
~~~

This is an **illustrative class field snippet**, requiring `import java.time.format.DateTimeFormatter;`. Threads sharing `API_TIMESTAMP` cannot alter its configuration while formatting or parsing.

What matters is the **scope of that guarantee**: an immutable formatter does not mean every object passed into it or every output buffer is thread-safe. Nor does it turn a `LocalDateTime` into a global timestamp if offset/zone data is missing, or make a shared `ArrayList` holding parse results safe when multiple threads write to it simultaneously.

This lesson focuses on **reusing immutable formatters across multiple threads** under **Date-Time Formatting**: safe sharing principles; `static final`, dependency injection, locale/zone variants, and strict parsing configuration; comparing formatters with builders; boundaries of `formatTo`, mutable inputs, and external state; cache design; a multi-threaded example; performance, testing, and common pitfalls. All concepts/APIs covered **remain applicable in modern Java**; the complete program uses only APIs available since Java 8 and runs on JDK 17+.

## 1. Why does immutability enable sharing a formatter?

A formatter defines rules such as:

- Pattern for printing/parsing date-time fields: `uuuu-MM-dd`, `dd MMM uuuu HH:mm`, `HH:mm:ssXXX`.
- `Locale` used to parse/print month names, weekday names, and localized formats.
- `ResolverStyle` specifying how parsed fields resolve into valid date-times.
- Override `ZoneId` when formatting or parsing with regional context.
- `DecimalStyle`/Chronology when applications need specific rules.

When a formatter object is **mutable**, one thread can modify its configuration right while another thread is using it; outcomes then depend on access timing and race conditions can occur.

`DateTimeFormatter` is designed the opposite way. Once created, an instance's configuration cannot change. Processing methods may use **per-call** temporary data internally without letting other threads observe any mutation of the formatter. The Java API explicitly specifies this class as **immutable and thread-safe**. As a result:

1. Thread A can format an `OffsetDateTime`.
2. Thread B can parse a `String` using the same formatter.
3. Thread C can format an `Instant` (if the formatter has an appropriate zone/fields).
4. **The formatter calls themselves** do not need to be wrapped in `synchronized`.

~~~java
DateTimeFormatter fmt =
    DateTimeFormatter.ISO_LOCAL_DATE;

String x = fmt.format(LocalDate.of(2024, 2, 29));
LocalDate y = LocalDate.parse("2024-02-29", fmt);
~~~

This is illustrative code requiring imports for `LocalDate` and `DateTimeFormatter`. Even when both statements run across multiple threads, the same formatter can be reused safely.

**Note:** this does not guarantee "one formatter instance creates only one temporary object on the JVM" or "zero memory allocation." The API guarantees **correctness and thread safety of the formatter**, not allocation counts, internal locking details, or a fixed speedup factor.

## 2. Common reuse pattern: `private static final`

A stable format shared across requests should be declared **once**:

~~~java
public final class TimestampFormats {
    private TimestampFormats() {
    }

    public static final DateTimeFormatter WIRE =
        DateTimeFormatter.ISO_OFFSET_DATE_TIME;

    public static final DateTimeFormatter DATE =
        DateTimeFormatter
            .ofPattern("uuuu-MM-dd", Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);

    public static final DateTimeFormatter DISPLAY_HCM =
        DateTimeFormatter
            .ofPattern("dd MMM uuuu HH:mm", Locale.ENGLISH)
            .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));
}
~~~

This is an **illustrative utility class snippet**; requires importing `java.time.ZoneId`, `java.time.format.DateTimeFormatter`, `ResolverStyle`, and `java.util.Locale`.

### Meaning of the three parts

- **`static`:** shares the formatter at the class level. Avoids re-parsing the same pattern on every request.
- **`final`:** the field reference cannot be reassigned after initialization. `final` communicates stable configuration intent and participates in safe field publication via class initialization.
- **`DateTimeFormatter` object:** the formatter itself is immutable/thread-safe by contract; **marking any arbitrary object's field `final` does not magically make that object thread-safe**.

Java guarantees class initialization is synchronized per JVM rules, so a reference initialized properly in `static final` has proper **safe publication** for threads reading it after class initialization.

If a formatter is runtime-configured per tenant/request, you do not have to force everything into `static final`. You can construct the appropriate version, hold it in immutable configuration, inject it via constructor, or cache it safely. Just never treat a **shared formatter** as mutable: the formatter stays immutable, while any **surrounding reference** that can change is what must be managed.

## 3. Using ISO formatter constants to avoid rebuilding patterns

Java supplies built-in formatters, such as:

| Constant | Example string | Typical type |
| --- | --- | --- |
| `ISO_LOCAL_DATE` | `2024-02-29` | `LocalDate` |
| `ISO_LOCAL_TIME` | `09:30:45` | `LocalTime` |
| `ISO_LOCAL_DATE_TIME` | `2024-02-29T09:30:45` | `LocalDateTime` |
| `ISO_OFFSET_DATE_TIME` | `2024-02-29T09:30:45+07:00` | `OffsetDateTime` |
| `ISO_ZONED_DATE_TIME` | `2024-02-29T09:30:45+07:00[Asia/Ho_Chi_Minh]` | `ZonedDateTime` |
| `ISO_INSTANT` | `2024-02-29T02:30:45Z` | `Instant` |
| `BASIC_ISO_DATE` | `20240229` | `LocalDate` |

These constants are pre-defined **immutable formatters**. They can be used directly inside services:

~~~java
private static final DateTimeFormatter ISO =
    DateTimeFormatter.ISO_OFFSET_DATE_TIME;

public String encode(OffsetDateTime value) {
    return ISO.format(value);
}

public OffsetDateTime decode(String text) {
    return OffsetDateTime.parse(text, ISO);
}
~~~

This snippet shows part of a class. The instant contract must still be clear: `ISO_LOCAL_DATE_TIME` **supplies no offset**, whereas `ISO_OFFSET_DATE_TIME` carries a concrete offset. Having "ISO" in the formatter name does not guarantee Java can infer a unique instant.

**Note on external protocols:** `ISO_ZONED_DATE_TIME` outputs `[Region/City]`, Java's ISO-like extension. Do not assume systems supporting pure ISO-8601 only can parse that part. Reusing a formatter does not substitute for schema alignment across services.

## 4. `with...` methods return a new formatter without modifying the shared one

A mistake that easily creates bugs is thinking `withLocale` or `withZone` modifies **the shared configuration**. In reality, they **return a formatter with a different configuration**, leaving the original instance unchanged.

~~~java
DateTimeFormatter base =
    DateTimeFormatter
        .ofPattern("dd MMM uuuu HH:mm", Locale.ENGLISH)
        .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

DateTimeFormatter utc =
    base.withZone(ZoneOffset.UTC);
~~~

Here:

- `base` continues displaying in `Asia/Ho_Chi_Minh`.
- `utc` has override zone `UTC`.
- If multiple threads are using `base`, creating `utc` **causes no unexpected configuration change** for those threads.
- Both formatters are immutable and independently shareable.

Similar methods:

| Method | Returned variant | Effect on old formatter |
| --- | --- | --- |
| `withLocale(locale)` | Formatter with different locale | Unmodified |
| `withZone(zone)` | Formatter with different override zone | Unmodified |
| `withResolverStyle(style)` | Formatter with different resolver policy | Unmodified |
| `withChronology(chrono)` | Formatter with override chronology | Unmodified |
| `withDecimalStyle(decimalStyle)` | Formatter with matching digit/sign style | Unmodified |
| `withResolverFields(fields)` | Formatter restricting fields used in resolution | Unmodified |

### Do not discard the return value of `with...`

~~~java
DateTimeFormatter english =
    DateTimeFormatter.ofPattern("dd MMM uuuu", Locale.ENGLISH);

english.withLocale(Locale.FRENCH); // Return value is discarded.

// english STILL has Locale.ENGLISH.
~~~

Right way:

~~~java
DateTimeFormatter french =
    english.withLocale(Locale.FRENCH);
~~~

Immutability does not guarantee every call allocates a "reference-new" object. If configuration does not change, the implementation can return the same instance; **never use `==` to verify a configuration update succeeded**. Inspect `getLocale()`, `getZone()`, `getResolverStyle()`, or actual format/parse behavior.

### `withLocale` does not alter chronology/timezone

`withLocale` primarily affects localization details of the formatter (such as month names and localized styles). It does not convert an `Instant` into Paris time or adjust fields to an arbitrary calendar. For zones, use `withZone` or convert the temporal via `atZone`. Newer JDKs offer specialized localization APIs, yet **none are needed to understand or use Java 8's `DateTimeFormatter` properly**.

## 5. An immutable formatter does not make input strings or output buffers safe

### 5.1. `format(temporal)` returns a separate `String` per call

~~~java
String text = formatter.format(temporal);
~~~

This is illustrative code assuming `formatter`/`temporal` are valid. `String` is immutable; separate calls do not force threads to share a mutable output buffer.

### 5.2. `formatTo(temporal, Appendable)` writes to a caller-provided object

The API supports:

~~~java
StringBuilder out = new StringBuilder();
formatter.formatTo(temporal, out);
~~~

`StringBuilder` is **not thread-safe** if multiple threads append to the same instance. `DateTimeFormatter.formatTo` can be called concurrently on **the same formatter**, yet if two threads write concurrently to **the same `StringBuilder`**, output can be corrupted or interleaved.

**Counter-example:**

~~~java
// SHARED_FORMATTER is a valid DateTimeFormatter,
// but SHARED_BUILDER is appended to by multiple threads.
private static final StringBuilder SHARED_BUILDER =
    new StringBuilder();

void unsafe(LocalDate day) {
    SHARED_FORMATTER.formatTo(day, SHARED_BUILDER);
}
~~~

This snippet only illustrates the idea (`SHARED_FORMATTER` is not declared) and is not a standalone runnable class.

**Right approach:** create a local `StringBuilder` per call, pass an independent buffer, or call `format` directly:

~~~java
String result = formatter.format(day);

// Or if appending multiple parts into one buffer:
StringBuilder local = new StringBuilder();
formatter.formatTo(day, local);
String resultFromBuffer = local.toString();
~~~

A formatting callback invoked from multiple threads can safely reuse the formatter; **mutable objects owned by callers still need their own thread-safety rules**.

### 5.3. Mutable `CharSequence` inputs must also be controlled

`parse(CharSequence)` accepts any `CharSequence`, not strictly `String`. If one thread mutates a `StringBuilder` while another thread parses it, the formatter does not make reading changing data safe.

~~~java
// Snapshot the input if the source is shared mutable data:
String stableInput = sharedBuilder.toString();

LocalDate result =
    LocalDate.parse(stableInput, DateTimeFormatter.ISO_LOCAL_DATE);
~~~

This is illustrative; `sharedBuilder` is created elsewhere. **Importantly:** taking the `toString()` snapshot itself must be coordinated properly if concurrent writers exist, otherwise the snapshot can still be inconsistent. Safest is accepting completed immutable `String`s from I/O boundaries or copying under proper synchronization.

## 6. Formatter immutability vs. mutable application state

Separate the layers:

1. **Formatter:** immutable, thread-safe.
2. **Standard date-time values:** `LocalDate`, `LocalDateTime`, `OffsetDateTime`, `Instant` are all immutable and thread-safe.
3. **Containers/variables holding data:** mutable `ArrayList`, `HashMap`, reassignable reference fields, unsynchronized caches... may **not be thread-safe**.
4. **Business logic and I/O:** databases, files, logs, queues, email sending... have their own concurrency contracts.

**Unsafe** example:

~~~java
List<String> results = new ArrayList<>();

// If multiple threads share results:
results.add(DateTimeFormatter.ISO_LOCAL_DATE.format(date));
~~~

The formatter remains safe; calling `results.add` on a shared `ArrayList` is not. Collect per-task results, use `Future`, thread-safe queues, appropriate collectors, or proper locking.

Another case:

~~~java
private static DateTimeFormatter current =
    DateTimeFormatter.ISO_LOCAL_DATE;

// One thread:
current = DateTimeFormatter.ofPattern("dd/MM/uuuu");

// Other threads read current.
~~~

This pattern uses a **mutable reference** shared across threads. Both old and new formatters are immutable, yet **publication, swap timing, and consistency policy for `current`** must be designed. For concurrent configuration updates, use `volatile`/`AtomicReference<DateTimeFormatter>`/atomic immutable config replacement or appropriate locking, rather than assuming immutability protects reference reassignment.

Even `volatile` does not make a multi-step workflow atomic. If a request needs a consistent configuration version throughout, **take one snapshot of the formatter reference at the start of the request** and pass that local variable, rather than reading the global field repeatedly and risking two versions.

## 7. `DateTimeFormatterBuilder` is a mutable builder—do not share during construction

`DateTimeFormatterBuilder` also resides in `java.time.format`, yet is **completely different from `DateTimeFormatter`**:

- The builder is **mutable**, used to assemble parsers/printers step by step.
- Oracle documentation states the builder is intended for **a single thread during configuration construction**.
- After `toFormatter()`, the resulting `DateTimeFormatter` is **immutable and thread-safe** and can be shared across threads.

~~~java
DateTimeFormatter fmt =
    new DateTimeFormatterBuilder()
        .appendPattern("uuuu/MM/dd")
        .toFormatter(Locale.ROOT)
        .withResolverStyle(ResolverStyle.STRICT);
~~~

This is illustrative code requiring imports for `DateTimeFormatter`, `DateTimeFormatterBuilder`, `ResolverStyle`, and `Locale`. `fmt` can be stored in `private static final` once constructed.

**Never share a builder calling `append...` across requests**:

~~~java
// Design to avoid:
private static final DateTimeFormatterBuilder SHARED_BUILDER =
    new DateTimeFormatterBuilder();

// Multiple threads calling SHARED_BUILDER.appendPattern(...)
// have no thread-safety guarantee.
~~~

`final` here only prevents reassigning the builder reference; it **does not make a mutable builder immutable**. This is a broad lesson: **read the class contract**, not just the package name or field modifiers.

If the builder is used once in a static initializer/class constructor and converted to `DateTimeFormatter`, that is proper usage. Do not retain the builder to keep appending while the formatter is already published.

## 8. Use the right formatter for the date-time type you have

Thread safety cannot fix missing data fields.

### 8.1. Local date-time without offset

~~~java
LocalDateTime local =
    LocalDateTime.of(2024, 2, 29, 9, 30, 45);

String text =
    DateTimeFormatter.ISO_LOCAL_DATE_TIME.format(local);
// "2024-02-29T09:30:45"
~~~

`LocalDateTime` has no zone/offset. Calling:

~~~java
// Counter-example: local lacks an offset to print.
DateTimeFormatter.ISO_OFFSET_DATE_TIME.format(local);
~~~

throws `DateTimeException` due to the missing offset field; this is not a race condition. To get a timestamp with an offset, obtain **real offset/`ZoneId` information**, e.g., associating the local time with `ZoneId.of("Asia/Ho_Chi_Minh")` per business rules.

### 8.2. Formatting an `Instant` as local time requires a `ZoneId`

`Instant` carries a point on the timeline, **not regional local date-time fields**. A pattern like `"uuuu-MM-dd HH:mm"` requires an override zone or a `ZonedDateTime` input.

~~~java
Instant instant =
    Instant.parse("2024-02-29T02:30:45Z");

DateTimeFormatter inHcm =
    DateTimeFormatter
        .ofPattern("uuuu-MM-dd HH:mm", Locale.ROOT)
        .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

System.out.println(inHcm.format(instant));
// 2024-02-29 09:30
~~~

`withZone` supplies the region allowing `Instant` to render local fields. Immutability ensures threads share the formatter and zone consistently; it **does not** let different time zones be swapped arbitrarily on the same instance. To display UTC, create a separate formatter via `inHcm.withZone(ZoneOffset.UTC)`.

### 8.3. Do not use a formatter to substitute for DST policy

Region `ZoneId` values such as `Europe/Paris` follow tzdb rules with gaps/overlaps. If input is only `LocalDateTime`, adding `withZone(zone)` to a formatter **does not define** which offset to choose when local time is ambiguous, nor magically give the data "a unique instant." You need an explicit policy using `ZoneRules.getValidOffsets` for nonexistent times, repeated times, and fixed instants vs. calendar wall times.

If a future scheduling app must preserve 09:00 Paris time under regional rules, store `LocalDateTime`, `ZoneId`, and the DST policy rather than saving only a summer offset taken from today's date.

## 9. `ResolverStyle`: one configuration must stay consistent across threads

When parsing, Java extracts fields from the string and **resolves** them into a valid date-time. `ResolverStyle` includes:

- **`STRICT`:** enforces valid date/time strictly.
- **`SMART`:** adjusts certain date fields intelligently.
- **`LENIENT`:** permits calendar normalization of out-of-range values per specific rules.

Built-in ISO formatters like `ISO_LOCAL_DATE` use `STRICT`. `DateTimeFormatter.ofPattern(...)` normally creates a formatter defaulting to `SMART`.

~~~java
DateTimeFormatter smart =
    DateTimeFormatter.ofPattern("uuuu-MM-dd", Locale.ROOT);

DateTimeFormatter strict =
    smart.withResolverStyle(ResolverStyle.STRICT);

LocalDate adjusted =
    LocalDate.parse("2024-02-30", smart);
// 2024-02-29

// LocalDate.parse("2024-02-30", strict)
// throws DateTimeParseException.
~~~

How this relates to sharing: `strict` and `smart` are **two separate immutable configurations** that can be used concurrently. Creating `strict` **does not alter** `smart` for another thread using it.

For transaction/due-date inputs, if nonexistent dates must be rejected, choose `STRICT` and unit-test it. If business rules intentionally "clamp to month-end," document the `SMART` policy; never let an accidental config change corrupt dates system-wide.

### `uuuu` differs from `yyyy` and `YYYY`

- `uuuu`: proleptic year; fits ISO dates during strict parsing without an era.
- `yyyy`: year-of-era; `STRICT` parsing may require era data.
- `YYYY`: week-based-year; can differ from calendar year around year-end/start.

For common ISO dates, `ofPattern("uuuu-MM-dd")` is clearer than `"yyyy-MM-dd"` in strict mode. Immutability locks in how symbols are interpreted, yet **cannot make an incorrect pattern right**.

## 10. `Locale` and time zone: reusing per explicit configuration

When serving multiple user groups, avoid one global formatter trying to mutate locale per request. Instead, start from a **base formatter** and create variants:

~~~java
DateTimeFormatter base =
    DateTimeFormatter.ofPattern(
        "dd MMM uuuu", Locale.ENGLISH);

DateTimeFormatter french =
    base.withLocale(Locale.FRENCH);

DateTimeFormatter german =
    base.withLocale(Locale.GERMAN);
~~~

These formatters do not affect one another. Store them in immutable configuration or cache them when variant counts are bounded.

### 10.1. `Locale` can affect output, not stored data

`LocalDate.of(2024, 2, 29)` holds the same value whether formatted in English, French, or Vietnamese; only the month text differs by locale. For machine-to-machine communication, use an explicit ISO schema like `ISO_LOCAL_DATE` or `ISO_OFFSET_DATE_TIME` rather than UI-locale-dependent strings.

### 10.2. A fixed-configuration formatter does not freeze JDK locale/tzdb data

`DateTimeFormatter` immutability guarantees **instance configuration is not mutated**; it **does not promise** every JDK version, locale data set, tzdb, or time-zone rule in every environment produces identical output for every date. For example, `ofLocalizedDate(FormatStyle.LONG)` can pick up different patterns/data per runtime, and regions can change DST rules later.

For tests requiring exact outputs, specify `Locale` explicitly, use fixed inputs, set `ZoneId` explicitly, and verify runtime rules. Never accidentally rely on `Locale.getDefault()` or `ZoneId.systemDefault()` for reproducible API formats.

### 10.3. Is creating a formatter per request wrong?

No. Creating a formatter per request **remains functionally correct**, though repeating the same pattern/locale/zone on every request increases pattern parsing and unnecessary allocations. For rarely used **dynamic** configurations, creating an instance per request can be simpler and safer than a complex cache. Base performance decisions on measurements rather than premature optimization.

## 11. Designing a formatter cache when variants grow

When you have a few fixed formatters, use `static final` or DI singletons. When an application genuinely needs many combinations of pattern + locale + zone + resolver style, a small cache can help:

~~~java
ConcurrentMap<Locale, DateTimeFormatter> formats =
    new ConcurrentHashMap<>();

DateTimeFormatter forLocale(Locale locale) {
    return formats.computeIfAbsent(
        locale,
        key -> DateTimeFormatter.ofPattern(
            "dd MMM uuuu", key)
    );
}
~~~

This is an **illustrative partial class snippet**, requiring imports for `ConcurrentMap`, `ConcurrentHashMap`, `Locale`, and `DateTimeFormatter`. Each cached value is immutable, so once published, threads can format/parse concurrently. `ConcurrentHashMap.computeIfAbsent` coordinates associating a formatter with a key, avoiding non-atomic "check-then-put" races.

### Avoid cache keys missing distinguishing fields

If a formatter depends on **pattern, locale, zone, and resolver style**, keying solely by locale produces wrong results. Design an immutable key (value object) containing every distinguishing setting.

Never cache unbounded user-supplied arbitrary patterns if the key space can grow indefinitely; enforce cardinality limits, validate input, configure eviction, and measure memory. Techniques like LRU or dedicated caching libraries belong only where workloads justify them—not as defaults for a handful of ISO constants.

### Do not put side effects inside the mapping function

The formatter creation function should be **pure and lightweight**; do no I/O, billing, or external shared-state mutation. Cache implementations can change, and remapping callbacks across concurrent structures differ in retry semantics. Keep pattern parsing separate from non-idempotent business logic.

**Simplest** remains `private static final` when schemas are static. `ConcurrentHashMap` cannot fix a cache design lacking proper locale/zone policies.

## 12. Complete Java example: sharing formatters across 6 threads

The program **`SharedDateTimeFormatterDemo.java`** below has these characteristics:

1. Uses **the same `DateTimeFormatter` instance** to format/parse timestamps from multiple workers.
2. Uses a strict date formatter and a display formatter with an explicit `ZoneId`.
3. Creates a UTC variant using `withZone` without altering the HCM instance.
4. Demonstrates `DateTimeFormatterBuilder` is used only at configuration time, yielding an immutable formatter.
5. Uses `CountDownLatch` so workers start together; uses `Future.get()` to await completion and propagate exceptions; avoids having multiple workers write into a shared `ArrayList`.
6. Uses fixed input data so test output does not depend on the current clock or thread completion order.

All APIs in the program have existed since Java 8; compiles and runs on JDK 17+.

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class SharedDateTimeFormatterDemo {
    private static final int WORKERS = 6;
    private static final int PER_WORKER = 400;

    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    // Shared formatter for timestamps with UTC offset.
    private static final DateTimeFormatter API =
            DateTimeFormatter.ISO_OFFSET_DATE_TIME;

    // Explicit configuration, rejects nonexistent dates.
    private static final DateTimeFormatter STRICT_DATE =
            DateTimeFormatter
                    .ofPattern("uuuu-MM-dd", Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    // Shared display formatter, fixed zone and locale.
    private static final DateTimeFormatter DISPLAY_HCM =
            DateTimeFormatter
                    .ofPattern(
                        "dd MMM uuuu HH:mm", Locale.ENGLISH)
                    .withZone(BUSINESS_ZONE);

    // withZone returns a new formatter without modifying DISPLAY_HCM.
    private static final DateTimeFormatter DISPLAY_UTC =
            DISPLAY_HCM.withZone(ZoneOffset.UTC);

    private static final DateTimeFormatter SMART_DATE =
            DateTimeFormatter
                    .ofPattern("uuuu-MM-dd", Locale.ROOT);

    // Builder is used only during configuration.
    private static final DateTimeFormatter BUILT =
            new DateTimeFormatterBuilder()
                    .appendPattern("uuuu/MM/dd")
                    .toFormatter(Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    private SharedDateTimeFormatterDemo() {
    }

    public static void main(String[] args) throws Exception {
        OffsetDateTime base = OffsetDateTime.parse(
                "2024-02-29T09:30:45+07:00", API);
        Instant instant = base.toInstant();

        System.out.println("api=" + API.format(base));
        System.out.println("instant=" + instant);
        System.out.println("date="
                + STRICT_DATE.format(base.toLocalDate()));
        System.out.println("displayHcm="
                + DISPLAY_HCM.format(instant));
        System.out.println("displayUtc="
                + DISPLAY_UTC.format(instant));
        System.out.println("originalZone="
                + DISPLAY_HCM.getZone().getId());
        System.out.println("otherZone="
                + DISPLAY_UTC.getZone().getId());
        System.out.println("builder="
                + BUILT.format(base.toLocalDate()));

        System.out.println("smartAccepted="
                + LocalDate.parse("2024-02-30", SMART_DATE));

        try {
            LocalDate.parse("2024-02-30", STRICT_DATE);
            System.out.println("strictRejected=false");
        } catch (DateTimeParseException ex) {
            System.out.println("strictRejected=true");
        }

        ExecutorService pool =
                Executors.newFixedThreadPool(WORKERS);
        CountDownLatch ready = new CountDownLatch(WORKERS);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Integer>> futures = new ArrayList<>();

        try {
            for (int worker = 0; worker < WORKERS; worker++) {
                final int workerId = worker;

                Callable<Integer> task = () -> {
                    ready.countDown();
                    start.await();

                    int validated = 0;

                    for (int i = 0; i < PER_WORKER; i++) {
                        OffsetDateTime candidate =
                                base.plusSeconds(
                                    (long) workerId * PER_WORKER + i);

                        // Tasks share the same API formatter.
                        String wire = API.format(candidate);
                        OffsetDateTime roundTrip =
                                OffsetDateTime.parse(wire, API);

                        if (!candidate.equals(roundTrip)) {
                            throw new AssertionError(
                                "OffsetDateTime round trip");
                        }

                        // Tasks also share the display formatter.
                        String display =
                                DISPLAY_HCM.format(
                                    candidate.toInstant());

                        if (!display.equals(
                                DISPLAY_HCM.format(
                                    roundTrip.toInstant()))) {
                            throw new AssertionError(
                                "Display mismatch");
                        }

                        String dateText = STRICT_DATE.format(
                                candidate.toLocalDate());

                        if (!candidate.toLocalDate().equals(
                                LocalDate.parse(
                                    dateText, STRICT_DATE))) {
                            throw new AssertionError(
                                "LocalDate round trip");
                        }
                        validated++;
                    }
                    return validated;
                };

                futures.add(pool.submit(task));
            }

            ready.await();
            start.countDown();

            int total = 0;
            for (Future<Integer> future : futures) {
                total += future.get();
            }

            System.out.println("roundTrips=" + total);
        } finally {
            start.countDown();
            pool.shutdown();
        }
    }
}
~~~

### Compile and run

~~~bash
javac -encoding UTF-8 SharedDateTimeFormatterDemo.java
java SharedDateTimeFormatterDemo
~~~

**Expected output:**

~~~text
api=2024-02-29T09:30:45+07:00
instant=2024-02-29T02:30:45Z
date=2024-02-29
displayHcm=29 Feb 2024 09:30
displayUtc=29 Feb 2024 02:30
originalZone=Asia/Ho_Chi_Minh
otherZone=Z
builder=2024/02/29
smartAccepted=2024-02-29
strictRejected=true
roundTrips=2400
~~~

### Why can you trust this output?

- `base` uses leap day `2024-02-29` with offset `+07:00`, so `toInstant` is `2024-02-29T02:30:45Z`.
- `DISPLAY_HCM` uses English locale and zone `Asia/Ho_Chi_Minh`, displaying `09:30`; `DISPLAY_UTC` is a separate formatter with zone `Z`, displaying `02:30` while the original **remains unchanged**.
- The builder finished constructing the `uuuu/MM/dd` formatter; `2024/02/29` has valid date fields.
- `SMART_DATE` adjusts `2024-02-30` to `2024-02-29`, whereas `STRICT_DATE` rejects it.
- Each task processes distinct second offsets on **the same immutable `base` data**. `WORKERS=6`, `PER_WORKER=400`, giving **2,400 round-trips**. Output totals are aggregated via `Future.get()` after tasks complete.
- Threads **do not mutate** a shared formatter, `StringBuilder`, or result `List`. `futures` is updated solely by the main thread; each task returns its count through `Future`.
- `CountDownLatch` creates a relatively simultaneous start to exercise concurrency across workers; it is not a speed benchmark.
- No `now()`, default time zone, or worker stdout writes occur. Task completion order cannot alter printed output.

**Scope of proof:** the example shows how to apply the thread-safety contract in a concrete program. Multiple clean runs do not replace API documentation and do not automatically prove a complex application is free of all data races.

## 13. Comparing approaches for creating and using formatters

| Approach | Valid? | When suitable | Cost/notes |
| --- | --- | --- | --- |
| `DateTimeFormatter.ISO_*` directly | Yes | Standard ISO schemas | No need to invent a custom pattern |
| `private static final DateTimeFormatter` | Yes | Stable shared pattern/locale/zone | Built once, shared across all requests |
| Formatter created in constructor, held in `final` field | Yes | Service with per-instance configuration | Immutable config, easy to inject and test |
| `withLocale/withZone` creating variants on demand | Yes | Multiple users/regions | Retain variants if reused heavily |
| Local `new DateTimeFormatterBuilder()` then `toFormatter()` | Yes | Complex configuration | Mutable builder used only during setup |
| Creating `ofPattern` per request | Yes | Dynamic config, infrequent calls | May cause extra pattern parsing/allocations |
| `ThreadLocal<DateTimeFormatter>` out of fear of races | Usually unnecessary | Rarely justified for other app reasons | `DateTimeFormatter` is already thread-safe |
| Sharing a `DateTimeFormatterBuilder` while mutating it | No | Inappropriate | Builder has no thread-safety guarantee |

The goal is **clarity and correctness before optimization**. For a few static schemas, ISO constants or `static final` suffice. For many tenant configurations, favor complete keys, immutable values, sensible cache policies, and thorough tests.

## 14. Common mistakes when sharing formatters

### Mistake 1 — Locking every `format`/`parse` call unnecessarily

~~~java
synchronized (FORMATTER) {
    return FORMATTER.format(value);
}
~~~

This is a counter-example inside a method (assuming `FORMATTER`/`value` are defined). Immutable formatters are already thread-safe; `synchronized` on a shared object creates unnecessary contention. Also note: value-based `java.time` objects should not be used as identity monitor locks. If business logic genuinely needs synchronization around an external resource, lock **that resource** with an appropriate lock, not the formatter arbitrarily.

### Mistake 2 — Thinking `withZone` mutates the shared formatter

~~~java
BASE.withZone(ZoneOffset.UTC);
// BASE retains its old configuration if the return value is ignored.
~~~

Use `DateTimeFormatter utc = BASE.withZone(ZoneOffset.UTC);`. Conversely, do not worry that creating a UTC variant will alter `BASE`'s output for other threads.

### Mistake 3 — Sharing a `StringBuilder` for output

`formatter.formatTo(value, sharedBuilder)` writes into a caller-supplied mutable object. If multiple workers append to the same unsynchronized builder, output corrupts even though the formatter is safe. Use `formatter.format(value)` or a per-call buffer.

### Mistake 4 — Same formatter, wrong date-time type logic

`ISO_OFFSET_DATE_TIME` does not invent an offset for `LocalDateTime`. If input lacks zone/offset, determine business policy first. Never mask `DateTimeException` by attaching UTC arbitrarily.

### Mistake 5 — Assuming `final StringBuilder`/builder makes it safe

`final` protects against reassigning the reference, **not** against mutating the instance's internal state. `DateTimeFormatterBuilder` is a prime example.

### Mistake 6 — Using `yyyy` or `YYYY` with the wrong year semantics

In strict parsing, `yyyy` is year-of-era and may require an era; `YYYY` is week-based-year, not calendar year. Use `uuuu` when wanting ISO proleptic years. Test the Dec 31–Jan 01 boundary.

### Mistake 7 — Using a `SMART` formatter when inputs must be strictly valid

`ofPattern` defaults to `ResolverStyle.SMART`. When Feb 30 must be rejected, add `withResolverStyle(STRICT)`; threads can share the strict formatter with zero locking.

### Mistake 8 — Relying on default `Locale`/Zone and expecting identical server outputs

Same formatter logic can produce different display output due to environment locale, zone, or tzdb. For APIs requiring stable output, pass locale and zone explicitly.

### Mistake 9 — Assuming recreating formatters per request is the only way to avoid data races

This is unnecessary for `DateTimeFormatter`. Recreating can increase allocations while failing to fix races on a shared `ArrayList` or mutable business state.

### Mistake 10 — Swapping a global formatter reference without a visibility strategy

Both old and new formatters are immutable; yet a global `currentFormatter` field updated by one thread and read by others still needs safe publication/visibility and a per-request consistency policy. Use immutable config, `volatile`/`AtomicReference` as appropriate.

### Mistake 11 — Using a mutable builder as a singleton across multiple threads

Only use `DateTimeFormatterBuilder` during configuration setup (typically in one thread), call `toFormatter`, and share the resulting formatter.

### Mistake 12 — Caching formatters keyed by locale while pattern/zone vary

Cache keys must capture every component affecting output. If unbounded user patterns serve as keys, cache memory can grow without bound.

### Mistake 13 — Using custom callbacks/`TemporalAccessor` with shared mutable state

`DateTimeFormatter` interacts with `TemporalAccessor`, `TemporalQuery`, `TemporalField`, or application implementations. Thread safety of standard formatters **does not make** a custom mutable `TemporalAccessor` thread-safe. If threads share custom implementations, check their synchronization contracts.

### Mistake 14 — Assuming thread safety guarantees extreme speed in every workload

Thread safety is correctness, **not a benchmark**. Pattern/locale lookups, zone conversions, input lengths, GC, and application contention all affect speed. Use JMH if optimization is an actual goal.

### Mistake 15 — Skipping boundary dates and invalid input tests

Concurrency is only part of the picture. Test leap years, nonexistent dates, midnight boundaries `00:00`/`23:59`, `+/-` offsets, localized month names, DST gaps/overlaps when using zones, and nanosecond precision if needed. Never assume a formatter reused safely across threads guarantees schema or logic correctness.

## 15. Concurrency testing and realistic benchmarking

To test shared formatter usage:

1. **Pin configuration:** pattern, locale, zone, resolver style, and test data.
2. **Share the same formatter:** tasks hold the same `static final` reference or injected instance.
3. **Create independent inputs:** each task has its own strings/dates or shares immutable values.
4. **Round-trip:** `parse(format(x))` must match fields represented by the formatter; for `ISO_OFFSET_DATE_TIME` you can assert full `OffsetDateTime.equals`.
5. **Verify content:** do not merely count completed tasks—check formatted content and temporal types.
6. **Exercise edge cases:** leap days, midnight crossings, distinct offsets, DST zones.
7. **Thread-safe collection:** `Future`, queues/collectors, never appending to a shared unsynchronized `ArrayList` or `StringBuilder`.
8. **Propagate failures:** use `Future.get()` or equivalent so tests fail if any task throws.
9. **Ensure cleanup:** `shutdown()` the executor after testing; handle interruption per policy.
10. **Do not turn functional tests into speed claims:** functional tests do not reliably measure throughput or latency.

When real performance measurements are needed, use **JMH** and compare valid setups: ISO constants, per-call `ofPattern`, shared formatters, and localized/zoned workloads. Measure allocations, throughput, GC, and latency at target data sizes. Never rely on `System.nanoTime()` in a short loop to claim a shared formatter is an exact multiple faster.

**Key design point:** reusing immutable formatters avoids rebuilding configurations, yet its biggest benefit is **simplifying ownership, clarifying schemas, and preventing configuration drift while multiple threads run**.

## 16. Practical service checklist

- Is the shared formatter a standard **`DateTimeFormatter`**, not a mutable builder?
- Is it initialized once via `static final`, DI singleton, or equivalent safe publication when shared?
- Are the right ISO constants used for the data: local date, local datetime, offset datetime, instant?
- Are custom patterns pinned and using `uuuu`, `MM`/`mm`, `HH`, offset, or zone properly?
- Are `Locale`/`ZoneId` supplied explicitly where cross-server reproducibility is needed?
- Are return values of `withLocale`, `withZone`, `withResolverStyle` **captured** rather than discarded?
- If configuration changes at runtime, is there reference publication and per-request config snapshotting?
- Are inputs immutable `String`s or properly guarded `CharSequence`s when accessed by multiple threads?
- When using `formatTo`, does each thread have its own `Appendable`/`StringBuilder`?
- Are custom `TemporalAccessor`s and callbacks thread-safe if shared?
- Are parsed/formatted results collected into thread-safe containers or via `Future`/collectors per contract?
- If caching by tenant/locale/zone, are keys complete and cache size bounded?
- Are both correctness and negative paths tested, not just "no exception thrown"?
- Are unnecessary locks on the formatter avoided when no external mutable state needs protection?
- Have you distinguished thread safety from actual performance, benchmarking properly when optimizing?
- Are you aware runtime tzdb/locale data updates can change display output even while the formatter stays immutable?

**Conclusion:** `DateTimeFormatter` is **immutable and thread-safe** by Java's contract; reusing one instance via `private static final` or dependency injection is current, clear, and well suited to concurrent applications. `withZone`/`withLocale`/`withResolverStyle` produce separate configurations without mutating the shared one. Surrounding **mutable** objects—output `StringBuilder`s, builders under construction, result collections, mutable inputs, and mutable config references—**do not become thread-safe automatically**. Picking the right temporal type, locale, zone, resolver style, and round-trip tests matters just as much as reusing the formatter object.

## Official documentation

- [Oracle Java SE 26 — DateTimeFormatter: immutable and thread-safe; format/parse; withLocale, withZone, ResolverStyle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatter.html)
- [Oracle Java SE 26 — DateTimeFormatterBuilder: mutable builder intended for use from a single thread](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/DateTimeFormatterBuilder.html)
- [Oracle Java SE 26 — ResolverStyle STRICT, SMART, LENIENT](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/format/ResolverStyle.html)
- [Oracle Java SE 26 — java.time: main date-time types immutable/thread-safe](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/package-summary.html)
- [Oracle Java SE 26 — LocalDate and OffsetDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/OffsetDateTime.html)
- [Oracle Java SE 26 — ConcurrentHashMap for an optional safe formatter cache](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)

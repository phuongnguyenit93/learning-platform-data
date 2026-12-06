# Filtering with filter and Transforming with map

> **Java Stream · DATA_PROCESSING** — When building data processing pipelines with Java Collections and the Stream API, two foundational operations are `filter` (selecting elements to keep) and `map` (transforming elements). Both are *intermediate operations*, yet they have different contracts regarding **data types, element counts, order, laziness, and errors**. Understanding both operations properly is the foundation for normalizing, filtering, transforming, joining, grouping, aggregating, and verifying results—while avoiding confusing in-JVM Java Streams with batch/streaming/distributed platforms that provide checkpoints, watermarks, retries, and backpressure.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the exact signatures of `Stream.filter(Predicate)` and `Stream.map(Function)`.
2. Distinguish **selective keep/drop** from **one-to-one transformation**, understanding their impact on cardinality and data types.
3. Order `filter` and `map` semantically, especially when normalizing data before business filtering.
4. Understand **lazy evaluation**, terminal operations, short-circuiting, and single-use Streams.
5. Use `map` for type conversion, normalization, creating immutable records, and enrichment; avoid losing lineage or returning ambiguous `null`s.
6. Separate bad records into a branch carrying a `reason`, instead of silently filtering out data needed for reconciliation.
7. Use `mapToInt`/`mapToLong`, `Optional`, and `flatMap` in the right scenarios.
8. Avoid mutating sources inside lambdas, shared mutable state, and uncontrolled side effects when using parallel streams.
9. Write a Java 17 example from raw data to a daily Vietnam/regional revenue report.
10. Connect both operations to batch, micro-batch, event-time windows, CDC, state, retries, distributed dedup, and output publication.

## 2. Recognizing `filter` and `map` in a small example

```java
List<String> statuses = List.of(
    " PAID ", "CANCELLED", "paid", "FAILED"
);

List<String> normalized = statuses.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .toList();
// [PAID, CANCELLED, PAID, FAILED]

List<String> paid = statuses.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .filter("PAID"::equals)
    .toList();
// [PAID, PAID]
```

`map` turns each string into a normalized string; the element count stays four. `filter` keeps only elements matching the condition, leaving two elements afterward.

In terms of types (simplified generics):

```java
Stream<T> filter(Predicate<? super T> predicate);

<R> Stream<R> map(
    Function<? super T, ? extends R> mapper
);
```

| Property | `filter` | `map` |
|---|---|---|
| Lambda takes | One `T` | One `T` |
| Lambda returns | `boolean` | One `R` |
| Output | `Stream<T>` | `Stream<R>` |
| Element count | Does not increase; may decrease | One output per normally processed input |
| Purpose | Conditional selection | Normalization, calculation, type conversion, enrichment |
| Example | Keep `PAID` records | `RawOrder → NormalizedOrder` |
| Distinguish from | `distinct` (removes duplicates) | `flatMap` (one input → many outputs) |

**Remember:** `map` never removes elements by itself. If the mapper returns `null`, it can introduce a **null element** into the stream; if the mapper throws an exception, traversal may halt. Thus "map preserves cardinality" holds under the assumption that the function completes normally and the terminal traverses all considered elements.

### 2.1. `map` can change types

```java
record Customer(String id, String region) {}

List<Customer> customers = List.of(
    new Customer("C01", "Bắc"),
    new Customer("C02", "Nam")
);

List<String> regions = customers.stream()
    .map(Customer::region)
    .toList();
// [Bắc, Nam]
```

After mapping, the type changed from `Customer` to `String`. You **lose `customerId`** if you keep only `regions`; for auditable data, map to a new record preserving enough lineage rather than discarding fields needed during reconciliation.

### 2.2. `filter` is not dedup

```java
List<String> events = List.of("E01", "E01", "E02");
List<String> kept = events.stream()
    .filter(x -> x.startsWith("E"))
    .toList();
// [E01, E01, E02]
```

E01 is still duplicated. `distinct()` removes equal elements according to `equals`, but business dedup may require `(sourceSystem,eventId)` and detecting **same eventId with different payload**. Never substitute `filter` or whole-object `distinct` for the source's duplicate contract.

## 3. `filter`: boolean conditions and common mistakes

`Predicate<T>` is a function deciding whether an element is retained:

```java
Predicate<Integer> positive = n -> n > 0;

List<Integer> values = List.of(-1, 0, 5, 10);
List<Integer> accepted = values.stream()
    .filter(positive)
    .toList();
// [5, 10]
```

Predicates can be composed:

```java
Predicate<Order> paid =
    o -> o.status() == Status.PAID;
Predicate<Order> nonZero =
    o -> o.amount().signum() > 0;

List<Order> billable = orders.stream()
    .filter(paid.and(nonZero))
    .toList();
```

`Order`, `Status`, and `orders` are illustrative; a standalone Java 17 program appears in the practice section.

### 3.1. Nulls and check ordering

```java
List<String> raw = new ArrayList<>();
raw.add("A");
raw.add(null);
raw.add("B");

List<String> nonNull = raw.stream()
    .filter(Objects::nonNull)
    .map(String::strip)
    .toList();
// [A, B]
```

`List.of` disallows null elements. On collections containing nulls, calling `map(String::strip)` **before** filtering nulls can throw `NullPointerException`.

Even so, in production pipelines, dropping nulls without recording a reason can lose error records. When auditability is needed, map inputs to `Good/Bad` or an outcome carrying a `NULL_ROW` code, then separate valid and error branches.

### 3.2. `filter` can combine conditions, yet should not lump all failures into false

```java
.filter(o ->
    o != null
    && o.status() == Status.PAID
    && o.amount() != null
)
```

This snippet uses short-circuiting to avoid null dereferences. However, `amount=null` is a schema error, whereas `status=CANCELLED` is a valid record outside the KPI. Dropping both via one predicate **loses the reason** and prevents operators from distinguishing bad data quality from out-of-scope revenue.

Classify explicitly instead:

- `INVALID`: malformed format/schema/time/amount; needs a reason and quarantine.
- `FILTERED`: valid but outside the KPI, such as CANCELLED.
- `UNMATCHED`: missing reference data; needs a retry/defer/quarantine policy.
- `DUPLICATE`: the same logical event already processed; generates no new contribution.
- `CONFLICT`: same ID with different payload; never pick arbitrarily.

### 3.3. `filter` does not guarantee every lambda runs

```java
boolean anyLarge = List.of(1, 2, 100, 5)
    .stream()
    .filter(x -> x > 10)
    .anyMatch(x -> x > 50);
// true; may stop after finding 100.
```

Never place mandatory operations like audit logging or ACKs inside a predicate and assume a terminal `anyMatch` visited every input. The same applies to `findFirst`, `limit`, and other short-circuiting operations.

## 4. `map`: pure transformations and preserving clear data contracts

Example transforming strings to lengths:

```java
List<Integer> lengths = List.of("A", "JAVA", "DATA")
    .stream()
    .map(String::length)
    .toList();
// [1, 4, 4]
```

In data processing:

```text
RawOrder
  → map(normalize)       → NormalizedOrder
  → map(parse)           → ParseOutcome(Good/Bad)
  → filter(Good)         → ParseOutcome
  → map(extractGood)     → Order
  → filter(isPaid)       → Order
  → map(enrich)          → EnrichedOrder
```

Separating `map(normalize)` and `map(parse)` allows instrumenting both stages and writing isolated unit tests.

### 4.1. One input is not necessarily one success

```java
sealed interface ParseOutcome permits Good, Bad {}
record Good(Order value) implements ParseOutcome {}
record Bad(String eventId, String reason)
    implements ParseOutcome {}
```

Each input maps to **exactly one outcome**. Failures do not vanish; they become typed values with reasons that can be stored in a data-quality table.

```java
List<ParseOutcome> outcomes = raw.stream()
    .map(this::parse)
    .toList();

List<Bad> rejected = outcomes.stream()
    .filter(x -> x instanceof Bad)
    .map(x -> (Bad) x)
    .toList();

List<Order> good = outcomes.stream()
    .filter(x -> x instanceof Good)
    .map(x -> ((Good) x).value())
    .toList();
```

### 4.2. Why shouldn't errors be mapped to null?

```java
// Design lacking evidence if parseOrNull swallows errors:
List<Order> valid = raw.stream()
    .map(this::parseOrNull)
    .filter(Objects::nonNull)
    .toList();
```

When an amount `"bad"` is dropped, you lose track of how many records were lost, from which source, and why; revenue totals can look deceptively normal. Prefer `Bad(eventId,reason)` and a durable side output/quarantine.

### 4.3. `mapToInt`, `mapToLong`, and currency

```java
int total = List.of(2, 3, 5).stream()
    .mapToInt(Integer::intValue)
    .sum();
// 10
```

Primitive streams enable `sum`/`average`/`max` while avoiding unnecessary boxing. However, `int`/`long` can overflow; standard `sum` methods do not warn automatically in all cases. For revenue, use `BigDecimal` or smallest currency minor units with explicit overflow/rounding policies:

```java
BigDecimal total = orders.stream()
    .map(Order::amount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

### 4.4. `map` vs `flatMap`

```java
List<List<String>> pages = List.of(
    List.of("E01", "E02"),
    List.of("E03")
);

List<Integer> sizes = pages.stream()
    .map(List::size)
    .toList();
// [2, 1]

List<String> events = pages.stream()
    .flatMap(List::stream)
    .toList();
// [E01, E02, E03]
```

One page → one size is `map`; one page → many events is `flatMap`. In 1:N joins, `flatMap` requires controlling grain and fan-out, especially if the order record carries the **order-level** total amount and each joined line inherits that same number.

### 4.5. `map` should not erase lineage

```java
record Contribution(
    String eventId, String sourcePosition,
    String region, BigDecimal amount
) {}
```

Intermediate records with IDs support reconciliation, replay, and handling corrections. Mapping `Order→BigDecimal` too early can destroy the ability to prove which records contributed to which group.

## 5. Order of `filter` and `map` can change results

The following two snippets are **not equivalent** if the source is unnormalized:

```java
// Right when data has lowercase/whitespace:
statuses.stream()
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .filter("PAID"::equals)
    .toList();

// Wrong if " paid " must be accepted:
statuses.stream()
    .filter("PAID"::equals)
    .map(s -> s.strip().toUpperCase(Locale.ROOT))
    .toList();
```

### 5.1. Should you filter first or transform first?

| Context | Appropriate order | Reason |
|---|---|---|
| Status needs trim/upper | `map(normalize) → filter(isPaid)` | Predicate relies on canonical value |
| Source has system types definitely out of scope | `filter(allowedSource) → map(expensiveEnrich)` | Avoid enriching records certainly unneeded |
| Parsing can fail | `map(parseOutcome) → split Good/Bad` | Preserve reason and count errors |
| Decision relies on reference lookup | `map(enrich) → filter(isEligible)` | Predicate requires joined data |
| One raw produces many items | `flatMap(items)` | No longer one-to-one |
| Need to log every input | Record in a separate durable stage | Do not rely on short-circuit lambdas |

Never move `filter` ahead of `map` just assuming "filtering early is always faster": it can **alter semantics**. To swap them mathematically, you must prove the new predicate `q` over transformed value `f` satisfies `q(f(x))=p(x)` for all valid inputs, and does not alter error handling or side effects.

### 5.2. Conditional optimization

Filtering out an out-of-scope source before HTTP enrichment can save huge numbers of requests. Conversely, filtering raw `"paid"` before normalization can silently lose revenue. Optimization conditions must be proven by **data contracts and tests**, not by a profiler alone.

## 6. Lazy evaluation, terminal operations, and single-use

`filter`/`map` usually only build a pipeline description. A terminal operation triggers traversal:

```java
List<String> data = List.of("a", "bb", "ccc");

Stream<Integer> pipeline = data.stream()
    .filter(s -> s.length() > 1)
    .map(String::length);

// Data has not been consumed yet.
List<Integer> lengths = pipeline.toList();
// [2, 3]
```

A Stream can be operated upon only once:

```java
Stream<String> once = data.stream();
long count = once.count();

// once.toList(); // IllegalStateException: stream already consumed.
```

Common terminal operations:

| Terminal | Result | When used |
|---|---|---|
| `toList()` | Unmodifiable `List<T>` in Java 17 | Produces stage output |
| `count()` | `long` | Counts final pipeline elements |
| `anyMatch`/`allMatch` | `boolean` | Tests conditions; can short-circuit |
| `findFirst()` | `Optional<T>` | Finds an element per encounter order |
| `collect(...)` | depends on Collector | Grouping, toMap, joining |
| `reduce(...)` | aggregated value | Folds using an operator with a defined contract |
| `forEach(...)` | `void` | Consumes; never write unsynchronized shared mutable output |

**Note:** do not place critical logic in `peek` and treat it as a durable stage; with certain sources and terminals, optimizations may keep intermediates from executing as you imagine. Similarly, `map` does not promise every input will be visited when a terminal short-circuits.

### 6.1. `Stream.toList()` in Java 17

`Stream.toList()` returns a list that **does not support add/remove/set**. If structural edits are needed downstream:

```java
List<String> output = data.stream()
    .filter(s -> !s.isBlank())
    .toList();

List<String> mutable = new ArrayList<>(output);
mutable.add("new");
```

`Collectors.toList()` guarantees neither concrete list type nor mutability. When an `ArrayList` is needed, use `collect(Collectors.toCollection(ArrayList::new))`.

## 7. Non-interference and side effects

A safe mapper is a deterministic function that does not mutate the source:

```java
record Raw(String id, String status) {}
record Normalized(String id, String status) {}

static Normalized normalize(Raw raw) {
    return new Normalized(
        raw.id().strip().toUpperCase(Locale.ROOT),
        raw.status().strip().toUpperCase(Locale.ROOT)
    );
}
```

Broken code:

```java
List<String> ids = new ArrayList<>(
    List.of("E01", "E02", "E03")
);

ids.stream()
    .filter(id -> {
        ids.remove(id); // interferes with the collection being traversed.
        return true;
    })
    .toList();
```

On sources not designed for concurrent modification, this violates non-interference, potentially throwing `ConcurrentModificationException` or yielding unstable results; **never treat the absence of an exception as proof of correctness**.

Especially broken when switching to a parallel stream:

```java
List<String> shared = new ArrayList<>();

source.parallelStream()
    .map(this::normalize)
    .forEach(shared::add); // ArrayList is not thread-safe.
```

The right approach lets the terminal operation/collector coordinate results while keeping lambdas stateless/non-interfering:

```java
List<NormalizedOrder> normalized = source.parallelStream()
    .map(this::normalize)
    .toList();
```

Method signatures in examples are illustrative. `parallelStream` creates neither checkpoints, broker offsets, nor distributed state; it is parallelism within one JVM. When lambdas call REST/DB, you must control concurrency, timeouts, retry budgets, idempotency, and external side effects.

### 7.1. Encounter order and reproducibility

`List.stream()` has encounter order, whereas iterating `HashMap.entrySet()` generally has no guaranteed order. When producing fingerprints/reports, sort by `resultKey` instead of relying on `HashMap` order. `forEach` on a parallel stream also does not guarantee callback order; `forEachOrdered` handles encounter order where present, but does not solve shared state or transactions.

## 8. Parse with `map`, then split into two `filter` branches

A financial or reporting pipeline should not convert all parse errors into `null` and skip them:

```java
// Easily loses error information:
List<Order> valid = raw.stream()
    .map(this::parseOrNull)
    .filter(Objects::nonNull)
    .toList();
```

This snippet retains only successful items; `INVALID_AMOUNT`, `INVALID_TIME`, or missing IDs vanish without a dedicated audit. Use a **typed outcome**:

```java
sealed interface ParseOutcome permits Good, Bad {}
record Good(Order value) implements ParseOutcome {}
record Bad(String eventId, String reason)
    implements ParseOutcome {}

List<ParseOutcome> outcomes = raw.stream()
    .map(this::parseOutcome)
    .toList();

List<Bad> invalid = outcomes.stream()
    .filter(x -> x instanceof Bad)
    .map(x -> (Bad) x)
    .toList();

List<Order> valid = outcomes.stream()
    .filter(x -> x instanceof Good)
    .map(x -> ((Good) x).value())
    .toList();
```

One input record produces **one outcome**, allowing reconciliation:

\[
raw=good+bad.
\]

If one record has multiple invalid fields, the contract must specify **one prioritized reason** or a reason set for the same source record; never count one raw record multiple times just because it has multiple validation errors.

### 8.1. Branches after parsing

After filtering `Good`, we still need:

- **Dedup** by `(sourceSystem,eventId)` or the agreed business key.
- **Business filter**: e.g., keeping only `PAID` status for paid-revenue KPIs.
- **Reference lookup**: customers lacking a region become `UNMATCHED`, never defaulted to `Nam` or `Bắc`.
- **Group** by window/date matching `eventTime`.
- **Aggregate** using `count`, `BigDecimal`, and verifying group totals.

Do not confuse `filter` with the dedup layer; if two workers receive the same `eventId`, running `filter(x -> x.status==PAID)` on both does not prevent the event from being counted twice.

### 8.2. `Optional` for missing lookups, without replacing all error codes

Suppose we have a reference table:

```java
Map<String, String> regions = Map.of(
    "C01", "Bắc", "C02", "Nam"
);

record Enriched(Order order, String region) {}

List<Optional<Enriched>> lookedUp = paid.stream()
    .map(order -> Optional.ofNullable(
        regions.get(order.customerId())
    ).map(region -> new Enriched(order, region)))
    .toList();

long unmatched = lookedUp.stream()
    .filter(Optional::isEmpty)
    .count();

List<Enriched> included = lookedUp.stream()
    .filter(Optional::isPresent)
    .map(Optional::orElseThrow)
    .toList();
```

- The first `map` remains **one-to-one**: each paid order produces one `Optional`.
- `filter(Optional::isEmpty)` identifies missing lookups so reasons/source IDs can be recorded.
- `filter(Optional::isPresent)` selects successful lookups.
- `map(Optional::orElseThrow)` unwraps results to `Enriched`.

**Limitation:** `Optional.empty` does not distinguish a network error querying the customer table from a genuinely nonexistent customer. If the lookup is an RPC/DB call subject to timeouts, use a result distinguishing `FOUND/NOT_FOUND/TRANSIENT_FAILURE/CONFLICT`; never silently treat timeouts as unmatched.

### 8.3. Pinning reference versions

In batch processing, freeze a reference snapshot for the entire run. If customer C01 changes region while a worker is mapping enrichments, parts of the same report could use different versions.

In streaming with CDC and temporal joins, you must check the reference record's effective interval: `validFrom <= eventTime < validTo` if required by contract, and handle overlapping effective records. A simple `Map.get` does not ensure temporal correctness.

## 9. Java 17 Example: `map` to normalize, `filter` to classify, `map` to enrich

This hands-on exercise uses real data in a `List`, requiring no frameworks beyond Java 17. It models preserving the source and producing reconcilable stages.

### 9.1. Contract and data

- **14 raw records**; each has eventId, customerId, status, VND amount, and timestamp.
- **2 invalid records**: E04 has amount `"bad"`, E13 has a timestamp missing a UTC offset.
- **1 duplicate after normalization**: E02 resent in lowercase with whitespace and identical business payload.
- **2 FILTERED records**: E03 and E12 have status CANCELLED—valid, yet outside the PAID KPI.
- **1 UNMATCHED record**: E07 with customer C99 absent from the reference snapshot.
- Remaining **8 INCLUDED**, belonging to four `(businessDate,region)` groups; total **500,000 VND**.
- Source timestamps use UTC/offset; business date uses `Asia/Ho_Chi_Minh`, **never current processing time**.
- Each PAID event is an independent transaction in this example. When inputs are version updates of the same order, business versions and retractions are needed rather than simply distinct eventId.

| # | Event | Customer | Status | VND | Event time UTC | Outcome |
|---:|---|---|---|---:|---|---|
| 1 | E01 | C01 | PAID | 100000 | 01/11 09:00 | 01/11 Bắc |
| 2 | E02 | C02 | PAID | 80000 | 01/11 09:01 | 01/11 Nam |
| 3 | E03 | C01 | CANCELLED | 40000 | 01/11 09:03 | FILTERED |
| 4 | E04 | C02 | PAID | `"bad"` | 01/11 09:04 | INVALID_AMOUNT |
| 5 | E05 | C01 | PAID | 50000 | 01/11 18:00 | 02/11 Bắc |
| 6 | E06 | C02 | PAID | 70000 | 01/11 18:15 | 02/11 Nam |
| 7 | `" e02 "` | C02 | `" paid "` | 80000 | 01/11 09:01 | DUPLICATE E02 |
| 8 | E07 | C99 | PAID | 20000 | 01/11 09:02 | UNMATCHED |
| 9 | E08 | C01 | PAID | 30000 | 02/11 04:00 | 02/11 Bắc |
| 10 | E09 | C02 | PAID | 60000 | 01/11 20:00 | 02/11 Nam |
| 11 | E10 | C01 | PAID | 20000 | 01/11 10:00 | 01/11 Bắc |
| 12 | E11 | C02 | PAID | 90000 | 02/11 05:00 | 02/11 Nam |
| 13 | E12 | C02 | CANCELLED | 10000 | 01/11 09:10 | FILTERED |
| 14 | E13 | C01 | PAID | 12000 | `2026-11-01T10:30:00` | INVALID_TIMESTAMP |

### 9.2. Pipeline and cardinality flow

```text
source:                   14 RawEvent
  |
  +-- map(normalize)       14 NormalizedEvent
  |
  +-- map(parseOutcome)    14 ParseOutcome
        |-- filter(Rejected) → 2 invalid
        '-- filter(Accepted) → map(Event) → 12 valid
                |
                +-- dedup EventId → 1 duplicate
                '-- unique       → 11 events
                      |
                      +-- filter(PAID) → 9 paid
                      '-- 2 filtered CANCELLED
                            |
                            +-- map(reference lookup)
                            |     → 9 Optional<Enriched>
                            +-- filter(empty) → 1 unmatched
                            '-- filter(present)
                                   + map(unpack)
                                   → 8 included
                                         |
                                         '-- aggregate
                                             groups=4
                                             count=8
                                             revenue=500000
```

**Pedagogical point:** `map` steps preserve one outcome per input element (when completing normally); `filter` steps keep/drop by predicate; the **dedup** step must not be conflated with either concept.

### 9.3. Standalone Java 17 program

```java
import java.math.BigDecimal;
import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class FilterMapDataPipelineDemo {
    record RawEvent(
        String eventId, String customerId,
        String statusText, String amountText,
        String occurredAtText
    ) {}

    record NormalizedEvent(
        String eventId, String customerId,
        String statusText, String amountText,
        String occurredAtText
    ) {}

    enum Status { PAID, CANCELLED }

    record Event(
        String eventId, String customerId,
        Status status, BigDecimal amountVnd,
        Instant occurredAt
    ) {}

    sealed interface ParseOutcome
        permits Accepted, Rejected {}

    record Accepted(Event event)
        implements ParseOutcome {}

    record Rejected(String eventId, String reason)
        implements ParseOutcome {}

    record Enriched(Event event, String region) {}
    record GroupKey(LocalDate businessDate, String region) {}

    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue())
            );
        }
    }

    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static final Map<String, String> REGIONS =
        Map.of("C01", "Bắc", "C02", "Nam");

    static final Comparator<GroupKey> GROUP_ORDER =
        Comparator.comparing(GroupKey::businessDate)
            .thenComparing(GroupKey::region);

    static String upper(String s) {
        return s == null
            ? "" : s.strip().toUpperCase(Locale.ROOT);
    }

    static String trimmed(String s) {
        return s == null ? "" : s.strip();
    }

    static NormalizedEvent normalize(RawEvent raw) {
        // 1 RawEvent → 1 NormalizedEvent;
        // source is not mutated in place.
        return new NormalizedEvent(
            upper(raw.eventId()),
            upper(raw.customerId()),
            upper(raw.statusText()),
            trimmed(raw.amountText()),
            trimmed(raw.occurredAtText())
        );
    }

    static ParseOutcome parse(NormalizedEvent value) {
        String id = value.eventId();

        if (id.isBlank()) {
            return new Rejected("?", "MISSING_EVENT_ID");
        }
        if (value.customerId().isBlank()) {
            return new Rejected(id, "MISSING_CUSTOMER");
        }
        if (!value.statusText().equals("PAID")
            && !value.statusText().equals("CANCELLED")) {
            return new Rejected(id, "INVALID_STATUS");
        }
        if (!value.amountText().matches("[0-9]+")) {
            return new Rejected(id, "INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(
            value.amountText()
        );
        if (amount.signum() <= 0) {
            return new Rejected(id, "INVALID_AMOUNT");
        }
        if (value.occurredAtText().isBlank()) {
            return new Rejected(id, "MISSING_TIMESTAMP");
        }

        try {
            // OffsetDateTime requires an offset/tz in the string.
            Instant eventTime = OffsetDateTime.parse(
                value.occurredAtText()
            ).toInstant();

            return new Accepted(new Event(
                id, value.customerId(),
                Status.valueOf(value.statusText()),
                amount, eventTime
            ));
        } catch (DateTimeParseException ex) {
            return new Rejected(id, "INVALID_TIMESTAMP");
        }
    }

    static RawEvent row(
        String id, String customer, String status,
        String amount, String occurredAt
    ) {
        return new RawEvent(
            id, customer, status, amount, occurredAt
        );
    }

    public static void main(String[] args) {
        List<RawEvent> source = List.of(
            row("E01", "C01", "PAID", "100000",
                "2026-11-01T09:00:00Z"),
            row("E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:00Z"),
            row("E03", "C01", "CANCELLED", "40000",
                "2026-11-01T09:03:00Z"),
            row("E04", "C02", "PAID", "bad",
                "2026-11-01T09:04:00Z"),
            row("E05", "C01", "PAID", "50000",
                "2026-11-01T18:00:00Z"),
            row("E06", "C02", "PAID", "70000",
                "2026-11-01T18:15:00Z"),
            row(" e02 ", "C02", " paid ", "80000",
                "2026-11-01T09:01:00Z"),
            row("E07", "C99", "PAID", "20000",
                "2026-11-01T09:02:00Z"),
            row("E08", "C01", "PAID", "30000",
                "2026-11-02T04:00:00Z"),
            row("E09", "C02", "PAID", "60000",
                "2026-11-01T20:00:00Z"),
            row("E10", "C01", "PAID", "20000",
                "2026-11-01T10:00:00Z"),
            row("E11", "C02", "PAID", "90000",
                "2026-11-02T05:00:00Z"),
            row("E12", "C02", "CANCELLED", "10000",
                "2026-11-01T09:10:00Z"),
            row("E13", "C01", "PAID", "12000",
                "2026-11-01T10:30:00")
        );

        // MAP 1→1: normalize WITHOUT dropping error records.
        List<NormalizedEvent> normalized = source.stream()
            .map(FilterMapDataPipelineDemo::normalize)
            .toList();

        // MAP 1→1: convert to typed outcome.
        List<ParseOutcome> outcomes = normalized.stream()
            .map(FilterMapDataPipelineDemo::parse)
            .toList();

        List<Rejected> invalid = outcomes.stream()
            .filter(p -> p instanceof Rejected)
            .map(p -> (Rejected) p)
            .toList();

        List<Event> valid = outcomes.stream()
            .filter(p -> p instanceof Accepted)
            .map(p -> ((Accepted) p).event())
            .toList();

        // Cross-source dedup; mutate a SEPARATE MAP
        // while iterating valid, never modifying valid itself.
        Map<String, Event> uniqueByEventId =
            new LinkedHashMap<>();
        int duplicates = 0;

        for (Event event : valid) {
            Event previous = uniqueByEventId.putIfAbsent(
                event.eventId(), event
            );
            if (previous == null) {
                continue;
            }
            if (!previous.equals(event)) {
                throw new IllegalStateException(
                    "EVENT_ID_CONFLICT " + event.eventId()
                );
            }
            duplicates++;
        }

        List<Event> unique =
            List.copyOf(uniqueByEventId.values());

        // FILTER by parsed business condition.
        List<Event> paid = unique.stream()
            .filter(e -> e.status() == Status.PAID)
            .toList();
        int filtered = unique.size() - paid.size();

        // MAP lookup: each Order → one Optional.
        List<Optional<Enriched>> lookedUp = paid.stream()
            .map(e -> Optional.ofNullable(
                REGIONS.get(e.customerId())
            ).map(region -> new Enriched(e, region)))
            .toList();

        long unmatched = lookedUp.stream()
            .filter(Optional::isEmpty)
            .count();

        List<Enriched> included = lookedUp.stream()
            .filter(Optional::isPresent)
            .map(Optional::orElseThrow)
            .toList();

        // Collect by (VN date, region) after filter/map.
        Map<GroupKey, Totals> report =
            included.stream().collect(Collectors.toMap(
                e -> new GroupKey(
                    e.event().occurredAt()
                        .atZone(BUSINESS_ZONE)
                        .toLocalDate(),
                    e.region()
                ),
                e -> new Totals(
                    1L, e.event().amountVnd()
                ),
                Totals::merge,
                () -> new TreeMap<>(GROUP_ORDER)
            ));

        long reportCount = report.values().stream()
            .mapToLong(Totals::count)
            .sum();

        BigDecimal revenue = report.values().stream()
            .map(Totals::revenue)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        boolean oneToOneMaps =
            source.size() == normalized.size()
            && normalized.size() == outcomes.size();

        System.out.printf(
            "source=%d normalized=%d outcomes=%d "
            + "valid=%d invalid=%d duplicate=%d "
            + "unique=%d filtered=%d paid=%d "
            + "unmatched=%d included=%d groups=%d%n",
            source.size(), normalized.size(), outcomes.size(),
            valid.size(), invalid.size(), duplicates,
            unique.size(), filtered, paid.size(),
            unmatched, included.size(), report.size()
        );

        System.out.println(
            "oneToOneMaps=" + oneToOneMaps
        );

        report.forEach((key, total) ->
            System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                key.businessDate(), key.region(),
                total.count(),
                total.revenue().toPlainString()
            )
        );

        System.out.printf(
            "reportCount=%d reportRevenue=%s%n",
            reportCount, revenue.toPlainString()
        );

        invalid.forEach(err ->
            System.out.println(
                "REJECT " + err.eventId()
                    + " " + err.reason()
            )
        );

        paid.stream()
            .filter(e -> !REGIONS.containsKey(e.customerId()))
            .forEach(e -> System.out.println(
                "UNMATCHED " + e.eventId()
            ));

        // Linear verification across every classification branch.
        if (!oneToOneMaps
                || source.size()
                    != valid.size() + invalid.size()
                || valid.size()
                    != duplicates + unique.size()
                || unique.size()
                    != filtered + paid.size()
                || paid.size()
                    != unmatched + included.size()
                || reportCount != included.size()
                || report.size() != 4
                || revenue.compareTo(
                    new BigDecimal("500000")
                ) != 0) {
            throw new AssertionError(
                "RECONCILIATION_FAILED"
            );
        }
    }
}
```

### 9.4. Expected output

```text
source=14 normalized=14 outcomes=14 valid=12 invalid=2 duplicate=1 unique=11 filtered=2 paid=9 unmatched=1 included=8 groups=4
oneToOneMaps=true
2026-11-01 | Bắc | count=2 | revenue=120000
2026-11-01 | Nam | count=1 | revenue=80000
2026-11-02 | Bắc | count=2 | revenue=80000
2026-11-02 | Nam | count=3 | revenue=220000
reportCount=8 reportRevenue=500000
REJECT E04 INVALID_AMOUNT
REJECT E13 INVALID_TIMESTAMP
UNMATCHED E07
```

### 9.5. Stage-by-stage reconciliation

```text
map(normalize) and map(parse):
  14 raw = 14 normalized = 14 outcomes

Parse:
  raw = valid + invalid
  14  = 12 + 2

Dedup:
  valid = duplicate + unique
  12    = 1 + 11

Business filter:
  unique = filtered + paid
  11     = 2 + 9

Reference lookup:
  paid = unmatched + included
  9    = 1 + 8

Report:
  SUM(group.count) = included = 8
  SUM(group.revenue) = 500000 VND
```

Date **01/11 in `Asia/Ho_Chi_Minh`**:

- Bắc: E01 100,000 + E10 20,000 = **120,000** (2 records).
- Nam: E02 80,000 = **80,000** (1 record).

Date **02/11**:

- Bắc: E05 50,000 + E08 30,000 = **80,000** (2 records).
- Nam: E06 70,000 + E09 60,000 + E11 90,000 = **220,000** (3 records).

E05 has UTC `2026-11-01T18:00:00Z`, which is 01:00 on 02/11 in Vietnam, so it does not belong to the 01/11 group.

### 9.6. Limitations of the illustrative code

- All sources/collections reside inside one JVM, without brokers, checkpoints, transactional sinks, or real distribution.
- `List.of` stores a structurally immutable source; the records/values in the demo are also immutable, though an unmodifiable list does not confer deep immutability on arbitrary mutable element types.
- Dedup with `LinkedHashMap` works on one thread and one source namespace. Multiple workers require partitioning by eventId / global state / unique constraints; state must survive retries.
- When the same `eventId` has a different payload, the code throws `EVENT_ID_CONFLICT` rather than picking the later arrival. Production must define business versions when these are valid updates.
- The two CANCELLED records are simply excluded from the PAID KPI; they do not represent refunds, negative entries, or corrections of a previously published record.
- Missing C99 is counted as unmatched; production must decide whether to defer/retry/backfill against the reference snapshot.
- Uses `BigDecimal` and positive integer VND amounts; currency conversion, rounding, overflow policies, and subtracting old contributions require separate modeling.
- The output here is the lesson's **expected output**, not yet compiled/QA-checked per STEP 4.

## 10. Performance, Ordered Streams, and Primitive Streams

### 10.1. Should `filter` be pushed to the front?

If only 5% of events belong to a target source, filtering early before HTTP enrichment can reduce requests—but only if the predicate **does not need** post-normalization/enrichment values, and dropped events are still accounted for per contract.

A conditionally valid optimization:

```text
source
  → filter(sourceSystem in scope)
  → map(parse/normalize)
  → map(expensiveEnrichment)
```

An invalid optimization:

```text
source containing " paid "
  → filter(rawStatus=="PAID")  ← drops erroneously
  → map(normalize)
```

### 10.2. Encounter order

A `List` source has encounter order; `filter` and `map` do not reverse order in an ordered stream. With `HashSet` or `HashMap`, input order is not guaranteed. When a deterministic report snapshot/fingerprint is needed, sort by the chosen key:

```java
List<String> keys = map.keySet().stream()
    .sorted()
    .toList();
```

`parallelStream().forEach(...)` does not guarantee callback order; `forEachOrdered` preserves encounter order when present, but can incur coordination overhead and does not fix data races inside lambdas.

### 10.3. Primitive streams when appropriate

`mapToInt`/`mapToLong` save boxing and offer integer aggregation operations:

```java
long totalItems = orders.stream()
    .mapToLong(Order::quantity)
    .sum();
```

However, overflow must be accounted for. For money and financial calculations, `BigDecimal` or integer minor units with overflow handling are usually safer than `double`. For distributed `AVG`, combine `(sum,count)` rather than averaging per-partition averages of different sizes.

### 10.4. Streams are not automatically faster than `for` loops

Streams express data flow cleanly, yet for algorithms needing intricate state, a `for` loop or custom collector can be clearer and allocate less. On large pipelines, measure CPU, heap, GC, throughput, latency, and error rate under identical sources/contracts. Never benchmark by letting one version drop invalid records while the other must retain quarantine records.

## 11. Connecting to Batch, Micro-batch, and Streaming Systems

### 11.1. Finite batch: Streams process each partition

A batch with a manifest of multiple files or partitions can use:

```text
Manifest S42
  P0 → map(parse) → filter(PAID) → map(contribution)
  P1 → map(parse) → filter(PAID) → map(contribution)
  P2 → map(parse) → filter(PAID) → map(contribution)
                   |
                   ↓
    global dedup/join/group + reconcile
                   |
                   ↓
          publish generation G17
```

`filter`/`map` inside each worker describe only **that JVM's element flow**. The batch system must also ensure:

- Each logical partition may run multiple **attempts**, yet only one partial is accepted.
- Input snapshot/manifest, schema, and reference versions are pinned.
- Global dedup by eventId/business key runs before global summation.
- Invalid/filtered/unmatched are counted, never silently dropped.
- Generation publishes only when all partitions complete and reconciliation equations PASS.

**A stream filtering properly on P0 does not stop E02 from being counted again on P1.**

### 11.2. Micro-batch: a filter/map call is not a checkpoint

Example:

```text
Batch N reads E01.
Stream.map(parse).filter(PAID).map(contribution).
Sink adds E01.
Process crashes before source offset commits.
Batch N replays E01.
```

Reprocessing runs the exact same mappers/predicates completely accurately, yet the sink still adds E01 twice without idempotency. You need:

- Source position consistent with checkpoint state.
- Durable seen-event IDs or ledger mutations.
- Sink commits using clearly scoped transactions/idempotency keys.
- Retry budgets and policies for unknown commit outcomes.
- Never ACK inputs before results or publication responsibilities are durably saved.

The Java Stream API **does not** provide these guarantees by default.

### 11.3. Continuous streaming: event time and watermarks

An event has:

```text
eventTime     = 2026-11-01T09:02:00Z
processingTime= 2026-11-01T09:17:00Z
```

If reporting uses event-time window `[09:00,09:05)`, the event still belongs to that window despite arriving late. Whether it updates an already-emitted window depends on:

- Watermarks across source partitions.
- Allowed lateness and state TTL.
- `TOO_LATE`/side output policy.
- Window upserts/retractions/result versions.
- Ability to recompute from history after state eviction.

Never write `filter(event -> event.occurredAt().isAfter(Instant.now().minus(...)))` when the business contract requires event-time windows: the same record could be kept or dropped differently on replay.

### 11.4. CDC and update data

Given records:

```text
Order O101/v1 amount=100000, region=Bắc
Order O101/v2 amount=120000, region=Nam
```

If the KPI needs **current state**, do not map both to positive contributions totaling 220,000. Select the valid business version or emit:

```text
retract old:
  (windowOld,Bắc)  -100000

apply new:
  (windowNew,Nam)  +120000
```

This definition differs from a payment/refund ledger where each event is its own journal entry. `filter`/`map` are tools to execute conversions, **they do not decide your business contract for you**.

### 11.5. Distributed: parallelism and consistency

In multi-worker systems:

- `parallelStream` runs only in one JVM and creates no distributed checkpoints.
- Local `HashMap`/`HashSet` do not see other workers' state.
- A source event may be replayed after a node failure.
- Reference snapshots can diverge across workers unless pinned.
- Two workers executing the same logical task may both write partials.
- Right map/filter with wrong-grain 1:N joins can still multiply revenue.

You need key-based distribution, conditional partial commits, global dedup/idempotency, fencing of stale writers, and report-generation reconciliation. Aggregations need mergeable partial state; `AVG` needs `sum/count`, and `COUNT DISTINCT` needs an appropriate merge mechanism rather than unconditionally summing local distinct counts.

### 11.6. Backpressure and system load

A Stream pipeline reading a large `List` may need chunking by capacity. Continuous streaming sources require throttling:

- Capacity-bounded and byte-bounded queues.
- Concurrency/rate limits for REST/DB enrichment.
- Timeouts/deadlines and retries with backoff + jitter.
- Durable snapshots/checkpoints before ACK.
- Monitoring consumer lag, retention, outbox pending, and watermark lag.
- Never filter out events merely to reduce backlog when business requires full data.

If source arrives at 5,000 events/s and sink handles 3,000 events/s over 10 minutes, an idealized backlog grows by **1,200,000 events**. Faster Java `filter` does not help if the real bottleneck is the sink; throttle the whole pipeline without ACKing lost data.

## 12. Testing `filter`/`map` Semantics Properly

### 12.1. Record-level invariants

For the example dataset:

```text
raw = normalized = outcomes = 14

raw = valid + invalid
14  = 12 + 2

valid = duplicate + unique
12    = 1 + 11

unique = filtered + paid
11     = 2 + 9

paid = unmatched + included
9    = 1 + 8

SUM(report.count) = included = 8

SUM(report.revenue) = 500000 VND
```

Branches are **mutually exclusive by processing order**. If an event contributes to multiple sliding windows, or joins into multiple line items, `SUM(group.count)=included` must be replaced by the count of **contributions** at the defined grain. Never blindly apply one example's equation to every data problem.

### 12.2. Test scenario table

| Test | Input/action | Expected result |
|---|---|---|
| `map` normalization | `" paid "` | `PAID` |
| Filter after normalize | `" paid "` | Keeps PAID record accurately |
| Filter raw before normalize | `" paid "` | Detects omission; pipelines are not equivalent |
| Map cardinality | 14 raw | 14 normalized and 14 outcomes |
| Parse amount | E04 amount `"bad"` | Separate `INVALID_AMOUNT` |
| Parse time | E13 missing offset | Separate `INVALID_TIMESTAMP` |
| Duplicate event | E02 and `" e02 "` | Counts 1 duplicate, sums once |
| Duplicate same ID diff amount | Alter E02 payload | CONFLICT, does not silently pick last |
| Business filter | E03/E12 CANCELLED | FILTERED, not INVALID |
| Reference lookup | E07/C99 | UNMATCHED handled per policy |
| UTC→VN date | E05 18:00Z 01/11 | Grouped under 02/11 |
| Grouped report | 4 groups | 8 events, 500,000 VND |
| Immutable input | Run full pipeline | Raw records unchanged |
| Short-circuit map | Terminal `anyMatch` | Do not expect all mappers called |
| Single-use stream | `count` then `toList` on same stream | Reuse prohibited |
| Null input | Collection containing null | `NULL_ROW` outcome or guard before dereference |
| Parallel lambda | Shared ArrayList in `forEach` | Design must be fixed; never trust output |
| Random input order | Shuffle event order | Group totals remain equal under stable dedup conflict policy |
| Changing ref snapshot | C01 switches region | New report carries contract/lineage |
| Event retry | Source redelivers E01 | Not summed twice at sink |
| One-to-many join | One order many items | Exact grain preserved |
| Missing source partition | Manifest expects P2 but missing | Do not publish FULL report |
| Watermark/late event | Old event arrives late | Handled per allowed lateness/correction |
| Sink timeout after commit | Retry mutation | Idempotency key prevents duplication |

### 12.3. Pure tests and property tests

For a pure `normalize` function, equal inputs must yield equal outputs. For a `filter` based on normalized status, differing input row orders must not change the set of retained events. For a 1→1 `map` that does not throw and runs under a full-traversal terminal, output outcome count must equal input count.

Key properties:

- **Purity:** mappers do not modify raw/source/reference data.
- **Idempotent normalization:** `normalize(normalize(x))` preserves the same business value where types/contracts allow.
- **Stage counts:** `source = good + bad`; `unique + duplicate = valid`.
- **Dedup conflict:** same ID with different payload never arbitrarily keeps first/last.
- **Group invariant:** sum counts and sum amounts match the included set.
- **Reproducibility:** same snapshot/algorithm/reference/timezone gives the same group map regardless of valid partition splits.
- **Replay safety:** replaying the same source event does not inflate published contributions when the sink is idempotent per contract.
- **Boundary time:** events near day/window boundaries are assigned per pinned `ZoneId`.

Passing a small test suite does not replace load testing or fault injection, especially when moving from a single-threaded JVM to a cluster.

### 12.4. Useful monitoring metrics

| Metric | Meaning |
|---|---|
| `raw_records_total` | Source records observed |
| `normalized_records_total` | Outcomes after normalization |
| `parsed_valid_total` | Valid parsed records |
| `parsed_invalid_total{reason}` | Invalid records by reason |
| `duplicate_events_total` | Duplicate records eliminated |
| `event_id_conflict_total` | Same-ID payload conflicts |
| `filtered_records_total{reason}` | Valid records outside KPI |
| `unmatched_reference_total` | Records missing reference lookup |
| `included_records_total` | Contributing records |
| `report_group_count` | Output group count |
| `report_revenue_vnd` | Total revenue per contract |
| `reference_lookup_latency_ms` | Enrichment latency |
| `consumer_lag`/`watermark_lag` | Source and event-time lag |
| `outbox_pending_count` | Pending outputs not yet committed |
| `reconciliation_failed_total` | Count of failed reconciliations |

Avoid using unbounded `eventId`/`orderId` values as metric labels; use logs/traces for per-record tracing with proper retention and access controls.

## 13. Common Mistakes

1. **"`filter` is just like `map` because both take lambdas."** Filter decides keep/drop; map produces a new value.
2. **"`map` drops nulls automatically."** Nulls can continue through the stream.
3. **"`filter` automatically deduplicates."** Matching duplicates still appear.
4. **"Always filter as early as possible."** Filtering before normalization can drop valid records wrongly.
5. **"On parse error, just return null."** Loses reason and source lineage.
6. **"INVALID and CANCELLED are both filtered."** The two branches have distinct meanings.
7. **"Missing reference means invalid customer."** May simply be unpropagated CDC/reference updates.
8. **"`Optional.empty` also covers DB timeouts."** You need outcomes distinguishing infrastructure errors.
9. **"`map` always runs immediately."** Intermediate operations are lazy.
10. **"The same Stream supports multiple terminal operations."** Streams are consumed once.
11. **"Terminal `anyMatch` visited every event."** It can short-circuit.
12. **"`peek` is suitable for ACKs or mandatory audit writes."** It is not.
13. **"Mapper modifying source doesn't affect the stream."** Violates non-interference.
14. **"`parallelStream` lets you share `HashMap`, `ArrayList` freely."** Causes races and data corruption.
15. **"`Stream.toList()` is always mutable."** Java 17 returns an unmodifiable list.
16. **"`Collectors.toList()` always returns `ArrayList`."** API does not guarantee a concrete type.
17. **"`map` can flatten nested collections."** Producing multiple outputs requires `flatMap`.
18. **"A single `Map.get` is a correct historical join."** Temporal joins require reference version/time semantics.
19. **"`map(Order::amount)` preserves all reconciliation info."** It can lose IDs, source positions, and group lineage.
20. **"`double` is always accurate for adding money."** Suffers from rounding and addition-order drift.
21. **"One event produces exactly one contribution in every KPI."** Sliding windows or multi-line joins differ.
22. **"Local `distinct` per partition equals job-wide dedup."** Events can span partitions.
23. **"Correct map/filter means checkpoints/ACKs are right."** Stream API lacks source/sink transactions.
24. **"Filtering CANCELLED suffices to handle corrections."** Retractions and business versions may be required.
25. **"Group late-arriving events by processing time."** Must follow the event-time contract.
26. **"If total revenue is right, each region/day is right."** Groupings can have offsetting errors.
27. **"Changing timezone only changes labels."** It can shift group boundaries.
28. **"On sink error, retry with a new mutationId."** Risks duplicating side effects.
29. **"No CME observed means parallel stream is safe."** Concurrency correctness requires proper safeguards.
30. **"Under high load, just filter out events to reduce lag."** Risks losing business data.

## 14. Practice Exercises

1. State the signatures of `filter` and `map`; how do their lambda types differ?
2. Given `[" paid ", "PAID", "CANCELLED"]`, write a pipeline that normalizes and then filters.
3. Swap the order in Question 2; identify which input is lost.
4. Given 100 input elements, how many elements does a pure 1→1 `map` that finishes normally produce?
5. Can `filter` turn one input into three outputs? Which operation fits?
6. Why does `map(x -> null)` not mean `x` was removed?
7. What error does `filter(Objects::nonNull)` prevent, and what information might it lose?
8. Write a `Predicate<Integer>` keeping even positive integers using `and`.
9. Use `map(String::length)` to convert `Stream<String>` to `Stream<Integer>`.
10. Use `mapToInt(String::length).sum()` to compute total string length.
11. Has a stream with only intermediate operations executed the normalize function yet?
12. Why can't you call `count` and then `toList` on the same `Stream`?
13. How do `findFirst` or `anyMatch` affect side effects inside a mapper?
14. Design `Good/Bad` for parsing amount/time without returning null.
15. Write two `filter` branches to split `ParseOutcome` into good and rejected.
16. If E02 appears twice with the same payload, does filtering for status PAID remove the duplicate?
17. If E02 appears with differing amounts, how should the conflict be handled?
18. Design an enrichment `map` returning `Optional<Enriched>` and count unmatched items.
19. Is `Optional.empty` sufficient to distinguish a missing reference from a DB timeout?
20. From the 14 raw rows in the table, compute `valid,invalid,duplicate,unique,filtered,paid,unmatched,included`.
21. Compute the four Vietnam-date revenue groups from the eight included events.
22. Explain which business date E05 (UTC 18:00 on 01/11) belongs to.
23. If global dedup of E02 were omitted, by how much would total revenue inflate?
24. If you use `Stream.toList()` and then call `add` on the result, what happens?
25. When a mutable `ArrayList` is needed, which collector explicitly requests that type?
26. Why does mapping to `BigDecimal` too early lose lineage?
27. If a batch has multiple partitions and one partition retries, what mechanism prevents adding its partial twice?
28. Why is local `distinct` insufficient when E02 arrives in two workers?
29. If reference C01 changes region mid-batch, how does pinning versions maintain consistency?
30. An event with `eventTime=09:02` arrives at `processingTime=09:17`; should `Instant.now` be used to filter it?
31. For a correction from amount 100,000 to 120,000, describe retracting before applying.
32. Design a test proving the mapper does not modify the source `List`.
33. Design a test verifying that parse/dedup/filter/join branches do not drop records unexpectedly.
34. If using `parallelStream` for enrichment, what limits and thread-safety properties are required?
35. Present an observability matrix of counters and group results to make a GO/NO-GO decision before publishing.

## 15. Summary

**`filter` answers "which elements to keep?", `map` answers "what is each element transformed into?"** Filter preserves element type and may decrease count; map can change types and produces one result per normally processed input. Both are **lazy intermediate operations**, so never place mandatory actions like ACKs, audits, database writes, or unguarded correctness counters inside lambda side effects.

A pipeline can be structured as:

```text
raw
  → map(normalize)
  → map(parse to Good/Bad)
  → filter(Good) / keep Bad in quarantine
  → map(extract Event)
  → dedup/conflict handling
  → filter(business policy)
  → map(enrich with versioned reference)
  → filter(eligible and matched)
  → map(to contribution with lineage)
  → group/aggregate
  → reconcile
  → publish
```

For **DATA_PROCESSING**, using `filter`/`map` properly is not the entire guarantee of results. Pipelines must also handle **source snapshots/offsets, event-time windows, state, retries, backpressure, idempotency, and output versions**, especially in batch, streaming, and distributed contexts. Preserve error branches and lineage, check source→result invariants, and compare per group before publishing.

**Remember:** Normalize before filtering if predicates depend on canonical values; `map` does not replace `filter`, `filter` does not replace dedup, and Java Streams do not replace engine transactions/checkpoints. Trust results only when **data is explicitly classified, each contribution is counted exactly once per contract, and reports reconcile consistently from source to output**.

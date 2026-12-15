# Processing Data with Compact Collections, Streams, and Optional (Java 9+)

## Lesson Objectives

A typical data-processing task combines three steps: **storing structured collections**, **filtering/transforming/aggregating data**, and **handling values that may be absent**. Starting in Java 9, you gain concise tools still fully supported in modern JDKs:

- `List.of(...)`, `Set.of(...)`, `Map.of(...)`, `Map.ofEntries(...)`: create **unmodifiable** collections suited for fixed inputs and lookup tables.
- `Stream.takeWhile(...)`, `dropWhile(...)`, `ofNullable(...)`, and `iterate(seed, predicate, next)`: expand how streams are constructed and sliced.
- `Optional.stream()`, `Optional.or(...)`, and `Optional.ifPresentOrElse(...)`: bridge optional results into stream pipelines and handle present/absent branches cleanly.

Core Java 8 APIs like `filter`, `map`, `flatMap`, `collect`, `groupingBy`, `findFirst`, and `Optional.ofNullable` remain essential building blocks alongside these additions. This lesson builds a complete order-reporting example that **compiles cleanly with `javac --release 9`** and runs on modern JDKs, then points out conveniences added in Java 10/16 so you never mix up API versions.

## 1. From Business Requirements to a Data Pipeline

Suppose a system receives a list of orders. Each order has an ID, product category, quantity, unit price in **the smallest currency unit (cents)**, and an optional coupon code. Requirements:

1. Store orders in insertion order, valid categories, category display names, and a discount rate lookup table.
2. Compute total gross revenue and net revenue after discounts; aggregate gross revenue by category.
3. Identify high-value order IDs and extract all non-null coupon codes actually used.
4. Look up an order by ID; if missing, try a fallback ID without returning `null`.
5. Distinguish filtering all matching elements from taking or dropping a **contiguous leading prefix** of an ordered stream.

```text
List<Order>             Set<String> / Map<...>
    |                           |
    |                      Immutable config
    v                           |
   stream() ---------------------+
    |
    +-- filter -> map -> sorted -> collect -> List
    |
    +-- mapToLong -> sum -> total amount
    |
    +-- groupingBy -> TreeMap -> report by category
    |
    +-- Optional<Order> -> map/flatMap/or/ifPresentOrElse
    |
    +-- Optional<String>.stream() / Stream.ofNullable -> optional codes
```

For small datasets, streaming the source list multiple times is normal: **each `orders.stream()` call opens a fresh stream**. You cannot run multiple terminal operations on a single already-consumed `Stream`.

## 2. Creating Compact Collections with Java 9 Factory Methods

### 2.1. List.of, Set.of, Map.of, and Map.ofEntries

```java
List<String> teams = List.of("backend", "frontend", "qa");

Set<String> statuses = Set.of("NEW", "PAID", "CANCELLED");

Map<String, Integer> discounts =
        Map.of("WELCOME", 10, "STUDENT", 5);

Map<String, String> labels = Map.ofEntries(
        Map.entry("books", "Books"),
        Map.entry("tools", "Tools"),
        Map.entry("stationery", "Stationery"));
```

These are valid Java fragments inside a method/class importing `java.util.*`. From Java 9 onward, `List.of`, `Set.of`, `Map.of`, `Map.entry`, and `Map.ofEntries` are part of the standard API.

| Factory | Characteristics | Constraints to Check |
| --- | --- | --- |
| `List.of(...)` | Ordered by arguments, permits duplicates | Disallows `null`; rejects `add`/`remove`/`set` |
| `Set.of(...)` | No duplicates, unmodifiable | `null` throws `NullPointerException`; duplicates throw `IllegalArgumentException`; iteration order unspecified |
| `Map.of(k,v,...)` | Small unmodifiable map | Up to **10 pairs** for `of` overloads; forbids `null` and duplicate keys |
| `Map.ofEntries(entry...)` | Unmodifiable map with arbitrary entry count | Forbids `null` and duplicate keys; iteration order unspecified |
| `Map.entry(k,v)` | Creates an entry for `Map.ofEntries` | Both key and value must be non-null |

Examples of invalid inputs to catch at construction time:

```java
List.of("a", (String) null); // NullPointerException
Set.of("a", "a");            // IllegalArgumentException
Map.of("x", 1, "x", 2);     // IllegalArgumentException
```

These three lines **illustrate each individual error**, not a sequential program that runs without catching exceptions. Rather than forcing factories to accept bad data, normalize/filter inputs or fail early.

### 2.2. Unmodifiable vs. deeply immutable

You cannot call `add`, `remove`, or `set` on collections returned by `List.of`/`Set.of`/`Map.of`. However, if an element itself is a **mutable object**, its observable state can still change:

```java
StringBuilder name = new StringBuilder("A");
List<StringBuilder> list = List.of(name);

name.append("B");
System.out.println(list.get(0)); // AB
```

This is the distinction between an **unmodifiable** collection and a **deeply immutable** object graph. In our order example below, every field on `Order` is `final` and holds primitives or `String`s, preventing unexpected mutation of source data.

`Collections.unmodifiableList(existingList)` creates an **unmodifiable view** over an existing list, so mutating `existingList` through its original reference still shows through the view. `List.of(...)` is not a view backed by an external `ArrayList`.

### 2.3. Ordering in List vs. Map/Set

`List.of` preserves argument order, making it suitable for `findFirst`, `takeWhile`, and `dropWhile`. `Set.of` and `Map.of` **make no iteration-order guarantees**; never rely on their `toString()` or `forEach()` order to produce deterministic reports.

When a report requires key-sorted output, wrap in a `TreeMap` or add a `sorted` step with an explicit comparator:

```java
Map<String, Integer> rates =
        Map.of("WELCOME", 10, "STUDENT", 5);

Map<String, Integer> sortedRates = new TreeMap<>(rates);
// sortedRates prints in key order: STUDENT before WELCOME
```

Establish **presentation order at the point of use** rather than guessing factory iteration order.

## 3. A Stream Is a Processing Pipeline, Not a New Collection

`Collection.stream()` creates a `Stream`. Intermediate operations like `filter`, `map`, `flatMap`, `distinct`, and `sorted` are typically **lazy**: the pipeline runs only when a terminal operation like `collect`, `sum`, `count`, `forEach`, or `findFirst` executes.

```java
List<String> ids = orders.stream()
        .filter(o -> o.grossCents() >= 10_000)
        .map(o -> o.id)
        .sorted()
        .collect(Collectors.toList());
```

This snippet uses the `Order` class and `orders` list from the complete program. Steps:

- `filter` discards orders below threshold.
- `map` converts each `Order` to its order ID string.
- `sorted` puts IDs in lexicographical order.
- `collect(Collectors.toList())` materializes the result into a `List`.

Note that `Collectors.toList()` **makes no guarantees** about the concrete `List` implementation or mutability. When you specifically need a mutable `ArrayList`, use `Collectors.toCollection(ArrayList::new)`. To collect an unmodifiable list in newer JDKs, see Section 8 to pick the right API for your target version.

### 3.1. Primitive numeric streams

Instead of boxing every `long` into `Long` before summing, use `mapToLong`:

```java
long revenue = orders.stream()
        .mapToLong(Order::grossCents)
        .sum();
```

`mapToLong` produces a `LongStream` to avoid unnecessary boxing during summation. For money, the example uses **integer cents** rather than `double` to avoid binary floating-point rounding inaccuracies. In production systems, specify rounding, tax, and discount rules explicitly; `Math.multiplyExact` helps catch integer overflow on multiplications.

### 3.2. Grouping and aggregation

```java
Map<String, Long> byCategory = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.category,
                Collectors.summingLong(Order::grossCents)));
```

`groupingBy` groups by the extracted key while `summingLong` totals each bucket. **Do not assume key iteration order** on the resulting map. When ordering matters, wrap with `new TreeMap<>(byCategory)` or pass `groupingBy(classifier, TreeMap::new, downstream)`.

When source data already resides in a collection and multiple reports are required, opening a fresh `Stream` per calculation is usually clearer and easier to test than cramming everything into one pass. For huge datasets, benchmark first before combining passes.

## 4. Four Key Java 9 Stream Additions

### 4.1. takeWhile: keep the leading matching prefix

```java
List<Integer> data = List.of(2, 4, 6, 1, 8);

List<Integer> prefix = data.stream()
        .takeWhile(n -> n % 2 == 0)
        .collect(Collectors.toList());
// [2, 4, 6]
```

On an **ordered stream**, `takeWhile` takes the longest contiguous prefix **from the start** matching the predicate, stopping at the first non-matching element. Consequently, `8` at the end is excluded.

Contrast with:

```java
List<Integer> allEven = data.stream()
        .filter(n -> n % 2 == 0)
        .collect(Collectors.toList());
// [2, 4, 6, 8]
```

`filter` inspects every element, whereas `takeWhile` stops at the **prefix boundary** of an ordered stream.

### 4.2. dropWhile: discard the leading matching prefix

```java
List<Integer> suffix = data.stream()
        .dropWhile(n -> n % 2 == 0)
        .collect(Collectors.toList());
// [1, 8]
```

`dropWhile` skips `2, 4, 6` and keeps `1, 8`. It does **not** filter out `8` later just because `8` satisfies the predicate.

On an **unordered stream** (such as `Set.of(...)` or after calling `unordered()`), `takeWhile`/`dropWhile` have no stable notion of a leading prefix; Java may keep or drop an arbitrary matching subset under unordered rules. **Never substitute them for `filter`** when you want all matching items regardless of order. On ordered parallel streams, prefix constraints can also add synchronization overhead.

### 4.3. Stream.ofNullable: zero or one element

```java
String coupon = null;

List<String> nonNull = Stream.ofNullable(coupon)
        .collect(Collectors.toList());
// []
```

`Stream.ofNullable(value)` produces a **single-element stream** when `value` is non-null, or an **empty stream** when `null`. It simplifies handling nullable fields from legacy objects:

```java
List<String> coupons = orders.stream()
        .flatMap(o -> Stream.ofNullable(o.coupon))
        .distinct()
        .sorted()
        .collect(Collectors.toList());
```

This snippet uses `Order` from the complete example. `flatMap` turns each coupon into 0 or 1 element and flattens the stream; `distinct` removes duplicates and `sorted` ensures deterministic output.

**Do not confuse `Stream.ofNullable(null)` with `Stream.of((String) null)`**: the latter yields a stream containing **one `null` element**, which breaks null-rejecting collectors or factories downstream.

### 4.4. Stream.iterate(seed, hasNext, next): finite sequences

```java
List<Integer> oneToFive = Stream.iterate(
        1, n -> n <= 5, n -> n + 1)
        .collect(Collectors.toList());
// [1, 2, 3, 4, 5]
```

This three-argument overload arrived in Java 9, mirroring `for (int n = 1; n <= 5; n++)`. Unlike the two-argument `iterate(seed, next)`, it includes an explicit termination condition. Never feed an infinite stream into a terminal operation that consumes all elements without `limit` or a stopping predicate.

## 5. Modeling Potentially Absent Values with Optional

`Optional<T>` represents either **a present value of type `T`** or **absence**. It fits return types of search or lookup methods such as `Optional<Order> findById(...)`. Never assign `null` to an `Optional` reference; wrap nullable inputs with `Optional.ofNullable(value)`.

| API | Meaning | Version |
| --- | --- | --- |
| `Optional.of(value)` | Present value; `null` throws `NullPointerException` | Java 8 |
| `Optional.ofNullable(value)` | Present if non-null, otherwise empty | Java 8 |
| `map(mapper)` | Transforms present value; mapper returning `null` yields empty | Java 8 |
| `flatMap(mapper)` | Mapper already returns `Optional<U>`, avoiding `Optional<Optional<U>>` | Java 8 |
| `orElse(value)` / `orElseGet(supplier)` | Unwraps value or supplies default | Java 8 |
| `orElseThrow(supplier)` | Throws an intentional exception if empty | Java 8 |
| `stream()` | Converts `Optional` into a 0- or 1-element `Stream` | **Java 9** |
| `or(supplier)` | If empty, tries a fallback `Optional` via supplier | **Java 9** |
| `ifPresentOrElse(consumer, runnable)` | Runs consumer when present, runnable when empty | **Java 9** |

All methods above remain active in modern Java. Additions like `Optional.isEmpty()` arrived in Java 11, so **omit them from code targeting `--release 9`**.

### 5.1. map and flatMap

Suppose an order exists, yet its `coupon` field may be `null`:

```java
Optional<String> coupon = findById(orders, "A02")
        .flatMap(o -> Optional.ofNullable(o.coupon));

Optional<Integer> percent = coupon.map(discountRates::get);
int value = percent.orElse(0);
```

This snippet references `findById` and `discountRates` from the complete program. `flatMap` is required because the mapper returns `Optional<String>`; using `map` would produce `Optional<Optional<String>>`, adding needless nesting.

If `discountRates.get(code)` returns `null` (an unknown coupon code), `Optional.map` yields empty. **Business rules** must decide whether an unknown code means "0% discount" or "invalid data"; in this learning example, coupons are vetted and missing codes default to 0. In production, validate inputs and either log or reject unknown codes per policy.

### 5.2. Optional.stream paired with Stream.flatMap

```java
List<String> couponCodes = orders.stream()
        .map(o -> Optional.ofNullable(o.coupon))
        .flatMap(Optional::stream)
        .distinct()
        .sorted()
        .collect(Collectors.toList());
```

Each `Optional<String>` becomes a stream of **0 or 1** strings; `flatMap` flattens them and drops absent values without calling `get()`. This pattern reads cleanly whenever a pipeline already deals with `Optional` objects.

When starting directly from a nullable field, `flatMap(o -> Stream.ofNullable(o.coupon))` is shorter and more direct; both yield the exact same coupon list here. Avoid creating intermediate `Optional` wrappers just to filter out nulls.

### 5.3. Optional.or and ifPresentOrElse

```java
Optional<Order> selected = findById(orders, "MISSING")
        .or(() -> findById(orders, "A02"));

selected.ifPresentOrElse(
        o -> System.out.println(o.id),
        () -> System.out.println("No order"));
```

`or` arrived in Java 9. It invokes its supplier only when the initial `Optional` is empty and **returns an `Optional`**. That makes it ideal for **trying a secondary lookup** while staying inside the `Optional` pipeline, whereas `orElseGet` unwraps a concrete `Order` instead of an `Optional<Order>`.

`ifPresentOrElse` (also Java 9) handles both present and absent branches cleanly. Avoid calling `Optional.get()` unchecked; prefer `map`, `orElse`, `orElseGet`, `or`, `ifPresentOrElse`, or `orElseThrow`.

**Eager vs. lazy evaluation:** `orElse(expensiveMethod())` always evaluates its argument before `orElse` runs, even when the `Optional` holds a value. `orElseGet(() -> expensiveMethod())` invokes the supplier only when empty. Choose `orElseGet` whenever computing the fallback is costly or has side effects.

## 6. Complete Integrated Program: Order Report

The program below uses **only APIs available in Java 9** (plus older still-supported APIs) so it compiles with `--release 9`. It avoids `record`, `var`, `Stream.toList()`, and later additions.

### 6.1. OrderReport.java

```java
import java.util.*;
import java.util.stream.*;
import static java.util.Map.entry;

public final class OrderReport {
    static final class Order {
        final String id;
        final String category;
        final int quantity;
        final long unitPriceCents;
        final String coupon;

        Order(String id, String category, int quantity,
              long unitPriceCents, String coupon) {
            this.id = Objects.requireNonNull(id);
            this.category = Objects.requireNonNull(category);
            if (quantity <= 0 || unitPriceCents < 0) {
                throw new IllegalArgumentException("Invalid order values");
            }
            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
            this.coupon = coupon;
        }

        long grossCents() {
            return Math.multiplyExact((long) quantity, unitPriceCents);
        }
    }

    static Optional<Order> findById(List<Order> orders, String id) {
        return orders.stream().filter(o -> o.id.equals(id)).findFirst();
    }

    static long netCents(Order order, Map<String, Integer> discountRates) {
        int rate = Optional.ofNullable(order.coupon)
                .map(discountRates::get).orElse(0);
        long gross = order.grossCents();
        return gross - Math.multiplyExact(gross, (long) rate) / 100;
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("A01", "books", 2, 5000, null),
                new Order("A02", "tools", 1, 12000, "WELCOME"),
                new Order("A03", "books", 1, 7000, null),
                new Order("A04", "stationery", 3, 2000, "STUDENT"),
                new Order("A05", "tools", 2, 8000, null),
                new Order("A06", "books", 1, 3000, "WELCOME")
        );

        Set<String> allowedCategories =
                Set.of("books", "tools", "stationery");
        Map<String, Integer> discountRates =
                Map.of("WELCOME", 10, "STUDENT", 5);
        Map<String, String> labels = Map.ofEntries(
                entry("books", "Books"),
                entry("tools", "Tools"),
                entry("stationery", "Stationery"));

        long gross = orders.stream().mapToLong(Order::grossCents).sum();
        long net = orders.stream()
                .mapToLong(o -> netCents(o, discountRates)).sum();

        Map<String, Long> byCategory = new TreeMap<>(
                orders.stream()
                        .filter(o -> allowedCategories.contains(o.category))
                        .collect(Collectors.groupingBy(
                                o -> labels.get(o.category),
                                Collectors.summingLong(Order::grossCents))));

        List<String> largeOrderIds = orders.stream()
                .filter(o -> o.grossCents() >= 10000)
                .map(o -> o.id)
                .sorted()
                .collect(Collectors.toList());

        List<String> couponCodes = orders.stream()
                .map(o -> Optional.ofNullable(o.coupon))
                .flatMap(Optional::stream)
                .distinct()
                .sorted()
                .collect(Collectors.toList());

        List<String> couponCodesNullable = orders.stream()
                .flatMap(o -> Stream.ofNullable(o.coupon))
                .distinct()
                .sorted()
                .collect(Collectors.toList());

        Optional<Order> fallback = findById(orders, "MISSING")
                .or(() -> findById(orders, "A02"));

        int discountForA02 = findById(orders, "A02")
                .flatMap(o -> Optional.ofNullable(o.coupon))
                .map(discountRates::get)
                .orElse(0);

        System.out.println("orders=" + orders.size());
        System.out.println("grossCents=" + gross);
        System.out.println("netCents=" + net);
        System.out.println("byCategory=" + byCategory);
        System.out.println("largeOrderIds=" + largeOrderIds);
        System.out.println("couponCodes=" + couponCodes);
        System.out.println("couponCodesNullable=" + couponCodesNullable);
        System.out.println("fallback=" + fallback.map(o -> o.id).orElse("NONE"));
        System.out.println("discountA02=" + discountForA02);
        findById(orders, "A03").ifPresentOrElse(
                o -> System.out.println("found=" + o.id),
                () -> System.out.println("found=NONE"));

        List<Integer> readings = List.of(2, 4, 6, 1, 8);
        System.out.println("takeWhile=" + readings.stream()
                .takeWhile(n -> n % 2 == 0)
                .collect(Collectors.toList()));
        System.out.println("dropWhile=" + readings.stream()
                .dropWhile(n -> n % 2 == 0)
                .collect(Collectors.toList()));
        System.out.println("iterate=" + Stream.iterate(
                1, n -> n <= 5, n -> n + 1)
                .collect(Collectors.toList()));
    }
}
```

### 6.2. Compiling and running

Open a terminal in the folder containing `OrderReport.java` on JDK 17 or newer. To confirm the sample **uses no APIs introduced after Java 9**, run:

```sh
javac --release 9 -encoding UTF-8 OrderReport.java
java OrderReport
```

Compiled with `javac --release 9` and verified on OpenJDK 24. **Exact stdout:**

```text
orders=6
grossCents=54000
netCents=52200
byCategory={Books=20000, Stationery=6000, Tools=28000}
largeOrderIds=[A01, A02, A05]
couponCodes=[STUDENT, WELCOME]
couponCodesNullable=[STUDENT, WELCOME]
fallback=A02
discountA02=10
found=A03
takeWhile=[2, 4, 6]
dropWhile=[1, 8]
iterate=[1, 2, 3, 4, 5]
```

### 6.3. Verifying the numbers and output

| ID | Category | Quantity | Unit Price (smallest unit) | Coupon | Gross Amount |
| --- | --- | ---: | ---: | --- | ---: |
| A01 | books | 2 | 5.000 | none | 10.000 |
| A02 | tools | 1 | 12.000 | WELCOME (10%) | 12.000 |
| A03 | books | 1 | 7.000 | none | 7.000 |
| A04 | stationery | 3 | 2.000 | STUDENT (5%) | 6.000 |
| A05 | tools | 2 | 8.000 | none | 16.000 |
| A06 | books | 1 | 3.000 | WELCOME (10%) | 3.000 |

Gross total is **54,000**. Discounts: A02 = 1,200; A04 = 300; A06 = 300; total discount **1,800**, leaving net revenue **52,200**. Category gross totals: Books = 20,000, Tools = 28,000, Stationery = 6,000. `new TreeMap<>(...)` yields sorted report keys: Books, Stationery, Tools.

The program intentionally never prints `Set.of`/`Map.of` entries in insertion order; coupon codes are `sorted()` before printing. That keeps output deterministic across JVM versions and JDK vendors.

### 6.4. Why the example combines these APIs this way

- `orders` uses `List.of` so input cannot be mutated via `add`/`remove`. Each `Order` keeps fields `final` to avoid mutation inside pipelines.
- `allowedCategories` uses `Set.of` for membership checks via `contains`, needing no iteration order.
- `discountRates` uses `Map.of` as a small, fixed, unmodifiable lookup table.
- `labels` uses `Map.ofEntries` for an easily extensible key-value table.
- `mapToLong(...).sum()` aggregates integer totals; `groupingBy` with `summingLong` computes per-category sums.
- `findById` returns `Optional<Order>`; `or` performs lazy fallback lookup; `ifPresentOrElse` handles both outcomes.
- `Optional::stream` filters out absent coupons via `flatMap`, while `Stream.ofNullable` offers a more direct option starting from a nullable string.
- `takeWhile` and `dropWhile` illustrate opposite sides of the **prefix boundary**, distinct from `filter`.

**Business scope limitation:** this example assumes inputs are pre-validated, discount percentages are valid, and all coupons are known. Discount rounding uses **integer division** in cents. Real billing systems must define rounding modes, taxes, currencies, and invalid-coupon policies; do not copy this example verbatim as financial invoicing logic without defining those rules.

## 7. Handling Duplicates, Nulls, and Invalid Data in Practice

### 7.1. Duplicates mean different things in List, Set, and Map

- `List.of("A", "A")` is valid: the list retains both elements.
- `Set.of("A", "A")` throws `IllegalArgumentException`: the factory rejects duplicates.
- `Map.of("A", 1, "A", 2)` throws `IllegalArgumentException`: duplicate keys are disallowed.
- Inside a `Stream`, `distinct()` removes duplicates by `equals`, rather than requiring duplicate-free input.
- With `Collectors.toMap(keyFn, valueFn)`, duplicate keys throw `IllegalStateException` unless a merge function is supplied; provide a merge function or use `groupingBy` for one-to-many grouping.

Example choosing an additive merge policy on key collisions:

```java
Map<String, Long> totals = orders.stream()
        .collect(Collectors.toMap(
                o -> o.category,
                Order::grossCents,
                Long::sum));
```

This snippet uses `Order`/`orders` from the main program. It aggregates category totals using `Long::sum`; still sort keys on display when deterministic ordering is needed. In production code, pass `Math::addExact` if overflow detection is required, as `Long::sum` wraps silently on overflow.

### 7.2. Nullable data: picking the right boundary

`List.of`/`Set.of`/`Map.of` all reject `null` elements (and `Map` rejects `null` keys/values), yet objects inside a `List` may hold nullable **fields**. When a field like `coupon` is legitimately optional:

```java
List<String> knownCoupons = orders.stream()
        .flatMap(o -> Stream.ofNullable(o.coupon))
        .collect(Collectors.toList());
```

If elements of an input collection themselves may be `null`, avoid passing that input straight to `List.of`. Decide at normalization time whether to **strip nulls** or **reject them**, rather than scattering `Optional.ofNullable` across downstream business logic to mask bad data.

### 7.3. Optional is not a catch-all error handler

`Optional.empty()` models "order ID not found", yet should not silently swallow file read errors, network failures, failed SQL queries, or corrupted data. Those failures require exceptions or explicit error states. `Optional` expresses **expected absence**, not error handling.

Avoid using `Optional` for fields or method parameters unless clearly warranted: it belongs primarily on **return types**. Avoid reverting to `null`-style checks via `Optional.get()` or triggering unexpected `NoSuchElementException`. When absence is an error, call `orElseThrow(() -> new IllegalArgumentException(...))`.

## 8. Collections and Streams in Newer JDKs

The primary lab uses Java 9 APIs to reflect when those features arrived. The utilities below **are current yet postdate Java 9**:

| API | Added In | Difference |
| --- | --- | --- |
| `List.copyOf(collection)`, `Set.copyOf`, `Map.copyOf` | Java 10 | Creates an unmodifiable copy of an existing collection/map; rejects nulls, may reuse compatible instances |
| `Collectors.toUnmodifiableList()` / `toUnmodifiableSet()` / `toUnmodifiableMap()` | Java 10 | Collects stream results into unmodifiable collections, rejecting nulls/duplicates accordingly |
| `Stream.toList()` | Java 16 | Collects directly into an **unmodifiable** list preserving encounter order if present |
| `Optional.isEmpty()` | Java 11 | Directly checks whether an `Optional` is empty |
| `Stream.mapMulti(...)` | Java 16 | Expresses one-to-many expansions efficiently in certain pipelines |

Example when targeting a Java 17 baseline:

```java
List<String> ids = orders.stream()
        .map(o -> o.id)
        .toList();  // Java 16+, unmodifiable result
```

This snippet assumes `orders` from the main example. When building with `--release 9`, use `collect(Collectors.toList())` as in the full program. **Never assume** a list returned by `Collectors.toList()` is mutable; Javadoc makes no mutability or concrete-type guarantee. Need a guaranteed `ArrayList`? Write:

```java
List<String> editable = orders.stream()
        .map(o -> o.id)
        .collect(Collectors.toCollection(ArrayList::new));
```

If you already hold a collection and want an unmodifiable snapshot on Java 10+, `List.copyOf(input)` works nicely (assuming no nulls). Never treat `Collections.unmodifiableList(input)` as an independent snapshot if `input` continues to be mutated.

## 9. Pitfalls to Avoid When Combining Stream and Optional

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `List.of` as mutable | `UnsupportedOperationException` on `add` or `set` | Wrap in `new ArrayList<>(source)` when mutation is needed |
| Passing `null` to collection factories | `NullPointerException` | Validate or sanitize inputs beforehand |
| Passing duplicate keys to `Map.of` | `IllegalArgumentException` | Define duplicate policy or use a merging collector |
| Relying on `Map.of`/`Set.of` order | Output varies across runs | Use `sorted`, `TreeMap`, or guaranteed ordered collections |
| Using `takeWhile` instead of `filter` | Drops matching items appearing after the first mismatch | Pick based on "prefix" vs. "all matching elements" semantics |
| Using `takeWhile` on unordered streams expecting a prefix | No stable prefix semantics | Keep encounter order or pick a different algorithm |
| Reusing a consumed `Stream` | `IllegalStateException` | Obtain a fresh `orders.stream()` |
| Calling `Optional.get()` when absent | `NoSuchElementException` | Use `map`, `orElse`, `orElseGet`, `or`, or `orElseThrow` |
| Using `map` when mapper returns `Optional` | Creates `Optional<Optional<T>>` | Use `flatMap` |
| Printing `groupingBy` map without sorting | Unstable output order | Use `TreeMap` or pass a `TreeMap::new` map factory |
| Mutating external state in `map`/`filter` | Unpredictable side effects and parallel bugs | Keep operations non-interfering and use proper collectors |
| Calling `parallelStream()` just "for speed" | Split overhead and side-effect hazards | Benchmark first; keep sequential for small ordered pipelines |
| Copying `Stream.toList()` into a Java 9 project | Compile failure because the API came in Java 16 | Stick to baseline APIs and verify with `javac --release ...` |

Additional notes: a `Stream` is not a result cache; it describes a computation. `peek` is meant primarily for debugging/observation rather than critical business side effects. On ordered streams, `findFirst` selects the first element; on unordered streams, `findAny` makes no predictability guarantee.

## 10. Small Experiments for Self-Practice

1. **No matching order:** change the fallback `"A02"` to `"MISSING2"`. Predict output: `fallback=NONE`. Explain why `or`'s supplier gets invoked.
2. **Increase A03 quantity from 1 to 2:** recalculate `grossCents` and `netCents`, then run to verify. Fresh streams built from `List` reflect updated initial data on each run.
3. **Add a coupon code to order A05:** inspect `couponCodes` and `couponCodesNullable`. Why is each code printed only once?
4. **Change `readings` to `List.of(1, 2, 4)`:** predict `takeWhile(n -> n % 2 == 0)` returns `[]`, while `dropWhile(...)` keeps the whole list. Compare with `filter`.
5. **Add a `null` element to `List.of`:** catch or observe the exception and propose an input-normalization rule.
6. **Use `Collectors.toMap` by category without a merge function:** predict the error when multiple orders share a category, then fix with `Long::sum` or `groupingBy`.
7. **Build an ordered group map:** replace `new TreeMap<>(...)` with `groupingBy(classifier, TreeMap::new, downstream)` and compare outputs.
8. **Switch baseline:** if your team uses Java 17, evaluate `Stream.toList()` and contrast it with `Collectors.toList()`; verify both with `--release 17`.

## 11. Project Implementation Checklist

- [ ] Separate fixed configuration data from mutable collections; pick `List.of`/`Set.of`/`Map.of` only when unmodifiable collections are desired.
- [ ] Validate nulls and duplicates right when ingesting data from APIs, databases, or files.
- [ ] Ensure encounter order when using `findFirst`, `takeWhile`, `dropWhile`, or ordered output; sort maps before printing.
- [ ] Use `filter` for all matching items and `takeWhile`/`dropWhile` exclusively for prefix logic.
- [ ] Use `mapToInt`/`mapToLong` and collectors instead of mutating external accumulator variables.
- [ ] Reserve `Optional` for intentional absence; never convert technical errors into `Optional.empty`.
- [ ] For optional fields inside streams, consider `Optional.stream` or `Stream.ofNullable`.
- [ ] Avoid stateful side effects inside pipelines; benchmark before introducing parallel streams.
- [ ] Decide explicitly whether collected results need mutability and choose collectors accordingly.
- [ ] Compile with `--release` matching your product baseline to catch post-baseline API usage early.

## Official Documentation

- [Java SE 25 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html)
- [Java SE 25 — List API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
- [Java SE 25 — Set API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html)
- [Java SE 25 — Map API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html)
- [Java SE 25 — Stream API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Java SE 25 — Collectors API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html)
- [Java SE 25 — Optional API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html)

**Self-check tip:** Javadoc marks the Java 9 additions noted here with `Since: 9`; when browsing modern Javadocs, avoid assuming every method listed on the page existed in Java 9. Our integrated example compiles under `--release 9` specifically to verify that version boundary.

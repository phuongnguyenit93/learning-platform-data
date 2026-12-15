# `Objects.isNull`, `Objects.nonNull`, and Data Filtering in Java

> **Module:** Java 8 — **Arithmetic**. This lesson explains `Objects.isNull` and `Objects.nonNull`, using them with `Stream.filter`, handling lists of boxed numbers containing `null`, distinguishing **missing data** from **zero**, filtering safely before unboxing/summing/averaging, and avoiding pitfalls when filtering nested records, grouping, sorting, `Optional`, or floating-point data. The APIs covered are from Java 8 and **remain applicable in current Java**.

## 1. Right mindset: `null` is a missing reference, not a number

Imagine a list of quantity measurements:

~~~text
[null, 0, 12, null, -3, 5]
~~~

Here:

- `null` means **there is no `Integer` object at that position**. Business logic might interpret this as missing, unmeasured, invalid data, or not applicable — yet Java does not decide which meaning is right.
- `0` is **a valid integer**. It must not automatically be equated with "no data".
- `-3` is a valid negative number; drop it only if the domain forbids negative values.
- `12` and `5` are valid positive numbers.
- If the data uses `Double`, `NaN` and `Infinity` are also **non-null `Double` values**, not `null`.

Summing the numbers that **have values**:

~~~java
List<Integer> numbers =
        Arrays.asList(null, 0, 12, null, -3, 5);

long total = numbers.stream()
        .filter(Objects::nonNull)
        .mapToLong(Integer::longValue)
        .sum();

// total == 14.
~~~

This is an **illustrative Java 8 snippet** requiring imports for `java.util.Arrays`, `java.util.List`, and `java.util.Objects`. It drops the two `null` references, **keeps 0 and negative values**, and sums `0+12-3+5=14`.

However, **dropping `null` elements is a business decision**, not a universal arithmetic rule. If numbers drive billing, auditing, or quality reporting, silently ignoring two missing measurements can be seriously misleading. Track missing-value counts and state statistical policies explicitly.

### 1.1. Three questions to answer before filtering

1. **Is `null` permitted to appear?** Lists from CSV, JSON, JDBC, maps, or external services can contain `null`.
2. **What does `null` mean?** Missing observation, data error, not applicable, or a condition requiring the whole batch to be rejected?
3. **After handling `null`, what denominator do statistics use?** Sums may match, yet the mean over valid elements differs from the mean treating missing as zero.

**Principle:** `Objects.nonNull` is a reference-filtering tool; it **does not replace a data contract**.

## 2. Exact definitions per the Java 8 API

`java.util.Objects` is a utility class containing static methods for object references. Two Java 8 methods:

~~~java
public static boolean isNull(Object obj)
public static boolean nonNull(Object obj)
~~~

Contract:

| Input value | `Objects.isNull` | `Objects.nonNull` |
| --- | --- | --- |
| `null` | `true` | `false` |
| `Integer.valueOf(0)` | `false` | `true` |
| `""` (empty string) | `false` | `true` |
| `"   "` (whitespace-only string) | `false` | `true` |
| Boxed `Double.NaN` | `false` | `true` |
| `Collections.emptyList()` | `false` | `true` |
| Any initialized object | `false` | `true` |

Example:

~~~java
System.out.println(Objects.isNull(null)); // true
System.out.println(Objects.nonNull(null)); // false
System.out.println(Objects.nonNull(0));    // true
~~~

On the last line, `0` is a primitive `int` that gets **autoboxed** into an `Integer` to match the `Object` parameter; that object is non-null. Never use `Objects.nonNull` to test whether a number is non-zero.

### 2.1. Equivalent to `== null` and `!= null`

For reference checking:

~~~java
Objects.isNull(value)   // equivalent to value == null
Objects.nonNull(value)  // equivalent to value != null
~~~

Both forms are valid. Inside an `if` statement, `value == null` is usually shorter and clearer:

~~~java
if (value == null) {
    return;
}
~~~

Inside `Stream.filter`, a method reference is often cleaner than a lambda:

~~~java
stream.filter(Objects::nonNull)
stream.filter(Objects::isNull)
~~~

Java 8 Javadoc even notes that these two methods were specifically designed for use as **`Predicate`s** in `filter`.

### 2.2. What they do NOT do

`Objects.isNull/nonNull`:

- Do not supply a default value.
- Do not instantiate a new object when `null`.
- Do not validate the contents of a `String` or object.
- Do not check whether a number is zero or negative.
- Do not check for `NaN`/`Infinity`.
- Do not check nested fields inside another object for `null`.
- Do not guarantee an object will **stay non-null** if a reference is updated concurrently.
- Do not validate business-rule validity.

**Nullness checks** merely return a boolean based on the reference at evaluation time.

### 2.3. Difference from `Objects.requireNonNull`

~~~java
Objects.requireNonNull(value, "value is required");
~~~

`requireNonNull` checks an object and **throws `NullPointerException` if `null`**. It fits method boundaries and constructors where an argument is mandatory; conversely, `nonNull` returns a boolean and fits pipelines that want to skip absent elements.

### 2.4. Difference from `Objects.equals`

~~~java
Objects.equals(null, null);       // true
Objects.equals(null, "hello");    // false
Objects.equals("a", "a");         // true
~~~

`Objects.equals(a,b)` compares two references null-safely per the equality contract; it does not replace filtering out `null` elements. Do not write `Objects.equals(x, null)` instead of `Objects.isNull(x)` just because both return the same boolean; `isNull` states intent directly.

## 3. Why does `Objects::nonNull` fit `Stream.filter`?

`Stream.filter` accepts a `Predicate<? super T>`, a function testing whether each element is retained. `Objects.nonNull(Object)` returns `boolean`. The method reference `Objects::nonNull` adapts into a predicate accepting any type `T` (because `Object` is the universal supertype).

~~~java
List<String> raw = Arrays.asList(
        "Java", null, "Stream", null, "NIO");

List<String> clean = raw.stream()
        .filter(Objects::nonNull)
        .collect(Collectors.toList());

// clean == ["Java", "Stream", "NIO"].
~~~

This is an **illustrative snippet** requiring an import for `Collectors`.

`filter(Objects::nonNull)` is logically equivalent to:

~~~java
.filter(item -> item != null)
~~~

For a null-only filter, **do not claim a method reference is always faster than a lambda**. The JIT can optimize both; choose readability, and benchmark if a hot path actually matters.

### 3.1. `Objects::isNull` retains missing elements

~~~java
long missingCount = numbers.stream()
        .filter(Objects::isNull)
        .count();

// missingCount == 2.
~~~

Because `isNull` returns `true` exclusively for `null` references, `filter` **retains `null`s** and `count()` reports how many are `null`. This pattern is useful for measuring missing-data rates before computing statistics.

### 3.2. `Stream.filter` is an intermediate operation

~~~java
Stream<Integer> pipeline = numbers.stream()
        .filter(Objects::nonNull);
~~~

`filter` is **lazy**: the list is not filtered immediately when building the pipeline. Elements are evaluated only when a terminal operation such as `collect`, `count`, `sum`, or `forEach` runs.

Moreover, `filter` **does not mutate the source list**. If `numbers` initially contains `null`, it still contains them after `collect`, unless external code explicitly modifies the list.

### 3.3. Single-use streams

A `Stream` instance cannot execute multiple terminal operations:

~~~java
// ANTI-PATTERN:
Stream<Integer> stream = numbers.stream()
        .filter(Objects::nonNull);
long count = stream.count();
// long total = stream.mapToInt(Integer::intValue).sum(); // Error: stream already operated upon.
~~~

To compute two metrics, open a new stream from the collection or use a collector/intermediate container.

### 3.4. A `null` element vs. an empty stream

~~~java
Stream<String> oneMissing = Stream.of((String) null);
long elements = oneMissing.count(); // 1.
~~~

`Stream.of((String)null)` is a stream **containing one `null` element**, not an empty stream. By contrast:

~~~java
Stream<String> empty = Stream.empty();
long elements = empty.count(); // 0.
~~~

And if **the collection variable itself** is `null`, calling `collection.stream()` throws NPE **before** `filter` ever has a chance to run. `Objects::nonNull` filters elements **only after a valid `Stream` exists**, not at outer layers.

## 4. Zero, missing data, and invalid data: three states

List:

~~~text
[null, 0, 12, null, -3, 5]
~~~

There are 6 positions in total:

| Statistic | Result | Why |
| --- | --- | --- |
| Total positions | 6 | Includes missing entries |
| Missing count | 2 | Two `null` values |
| Present count | 4 | `0, 12, -3, 5` |
| Present sum | 14 | `0+12−3+5` |
| Present average | 3.5 | `14/4` |
| Positive-only sum | 17 | `12+5` |
| Count equal to zero | 1 | Zero is a valid number |
| Negative count | 1 | `-3` is still present |

If business rules say "treat `null` as 0", the mean over **6 positions** is `14/6`, which **differs** from `14/4`. Never apply `filter(Objects::nonNull)` and then claim the denominator is still the original record count.

### 4.1. Filtering out missing values does not insert zeros

~~~java
List<Integer> present = numbers.stream()
        .filter(Objects::nonNull)
        .collect(Collectors.toList());
~~~

This drops the two missing entries. It **does not** insert `0`s into those two slots. If an algorithm requires equal length or positional alignment with a corresponding timestamp list, dropping elements breaks alignment.

### 4.2. Defaulting to zero can distort meaning

~~~java
List<Integer> withZeroDefault = numbers.stream()
        .map(n -> n == null ? 0 : n)
        .collect(Collectors.toList());

// [0, 0, 12, 0, -3, 5].
~~~

This is valid Java 8 code, yet erases the distinction between "observed 0" and "no observation". Do this **only if domain rules define missing as zero**, never merely for convenience when calling `sum`.

### 4.3. Bad data sometimes must be rejected, not filtered

If these numbers are **transaction prices**, a `null` entry may indicate a missing price bug. Silently dropping the item and summing the rest creates a wrong report with no error. Validate inputs and fail explicitly when fields are mandatory.

### 4.4. Classifying data rather than a bare boolean

In real systems, you often need three categories:

- `PRESENT`: a numeric value exists (including zero or negative).
- `MISSING`: no number provided.
- `INVALID`: a value exists yet violates schema, such as negative where forbidden, or `NaN` when disallowed.

`Objects.nonNull` distinguishes only `PRESENT-REFERENCE` from `NULL`. Identifying `INVALID` requires additional predicates and must not be conflated with `null`.

## 5. Filtering before unboxing and arithmetic

### 5.1. Autounboxing a `null` wrapper throws NPE

~~~java
Integer amount = null;

// ANTI-PATTERN:
int value = amount; // NullPointerException on unbox.
~~~

In a pipeline:

~~~java
// ANTI-PATTERN if numbers contains null:
long sum = numbers.stream()
        .mapToInt(Integer::intValue)
        .sum();
~~~

`Integer::intValue` must be invoked on each element. When an element is `null`, method invocation/unboxing fails with `NullPointerException`.

**Correct when policy permits skipping missing entries:**

~~~java
long sum = numbers.stream()
        .filter(Objects::nonNull)
        .mapToLong(Integer::longValue)
        .sum();
~~~

Here the `null` filter runs **before** invoking any method on `Integer`. `mapToLong` accumulates in `long` rather than `int`, reducing overflow risk when sums exceed `int`, though it **does not eliminate `long` overflow** on massive inputs.

### 5.2. Use `mapToInt` when the result range fits

~~~java
int sum = numbers.stream()
        .filter(Objects::nonNull)
        .mapToInt(Integer::intValue)
        .sum();
~~~

Adding `int`s **can overflow** if the sum exceeds `Integer.MAX_VALUE` or drops below `Integer.MIN_VALUE`. Never assume null filtering ensures arithmetic safety.

### 5.3. Average and `OptionalDouble`

~~~java
OptionalDouble average = numbers.stream()
        .filter(Objects::nonNull)
        .mapToInt(Integer::intValue)
        .average();

if (average.isPresent()) {
    System.out.println(average.getAsDouble()); // 3.5
}
~~~

`IntStream.average()` returns `OptionalDouble` because an empty stream has an **undefined average** under standard semantics.

When all elements are `null`:

~~~java
OptionalDouble none = Arrays.asList(
        (Integer) null, (Integer) null).stream()
        .filter(Objects::nonNull)
        .mapToInt(Integer::intValue)
        .average();

// none.isPresent() == false.
~~~

Never call `getAsDouble()` on `OptionalDouble.empty()`. Also do not assume `orElse(0.0)` is statistically right; substitute zero only when business rules dictate it.

### 5.4. Count and average must use the same filter policy

When reporting both sample count and average, ensure both share the exact same sample definition: present-only, positive-only, or including zero. Example:

~~~java
long presentCount = numbers.stream()
        .filter(Objects::nonNull)
        .count();

double average = numbers.stream()
        .filter(Objects::nonNull)
        .mapToInt(Integer::intValue)
        .average()
        .orElse(Double.NaN);
~~~

This illustrates a display policy: returning `NaN` for "no average" **only if downstream handles `NaN`**. Returning `OptionalDouble` in a domain model is usually clearer when data can be absent.

### 5.5. Primitive streams cannot contain `null`

`IntStream`, `LongStream`, and `DoubleStream` hold primitive numeric values, never `null`. Therefore:

~~~java
// ANTI-PATTERN: IntStream.filter expects an IntPredicate,
// not Objects::nonNull for an int element.
// IntStream.of(1, 2, 3).filter(Objects::nonNull);
~~~

Use `Objects::nonNull` **only on `Stream` of reference types** such as `Stream<Integer>`, `Stream<Double>`, or `Stream<Record>`; once converted to a primitive stream, no `null` exists to filter.

## 6. Filter placement in a pipeline determines safety

### 6.1. Right: filter before any dereferencing method

~~~java
List<String> cleaned = raw.stream()
        .filter(Objects::nonNull)
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .collect(Collectors.toList());
~~~

If `raw = [" A ", null, "  ", "B"]`, the result is `["A", "B"]`.

Step by step:

1. `Objects::nonNull` drops `null`.
2. `String::trim` runs only on non-null `String`s.
3. `isEmpty` drops empty strings remaining after trim.
4. `collect` builds a new `List`.

### 6.2. Wrong: mapping before filtering `null` elements

~~~java
// ANTI-PATTERN when raw contains null:
raw.stream()
        .map(String::trim)
        .filter(Objects::nonNull)
        .collect(Collectors.toList());
~~~

`String::trim` dereferences `null` and throws NPE **before** the filter runs. Putting the filter at the end cannot fix an error thrown earlier.

### 6.3. A mapper can introduce new `null`s

Even after filtering input elements, a mapper can return `null`:

~~~java
List<String> normalized = rows.stream()
        .filter(Objects::nonNull)
        .map(Row::getLabel)
        .filter(Objects::nonNull)
        .map(String::trim)
        .collect(Collectors.toList());
~~~

This is an **illustrative snippet** assuming a `Row` class with a nullable `getLabel()` returning `String`. The first filter protects `Row::getLabel`, and the second filter protects `String::trim`.

**Key takeaway:** `filter(Objects::nonNull)` does not guarantee **all downstream steps stay non-null**, because `map` can produce new `null`s.

### 6.4. Method references do not automatically check nested fields

~~~java
// ANTI-PATTERN: user object is non-null, yet user.getAge() can be null.
users.stream()
        .filter(Objects::nonNull)
        .mapToInt(user -> user.getAge())
        .sum();
~~~

If `getAge()` returns a `null` `Integer`, `mapToInt` unboxes and throws NPE. Write this explicitly:

~~~java
users.stream()
        .filter(Objects::nonNull)
        .map(User::getAge)
        .filter(Objects::nonNull)
        .mapToInt(Integer::intValue)
        .sum();
~~~

Both snippets are **illustrative** for a `User` class with a nullable `Integer` getter. There is no `User` class in the standalone demo, so do not copy these two fragments without declaring the model.

### 6.5. Never use `peek` to "fix nulls"

`Stream.peek` is mainly for observation/debugging, not business transformations or critical side effects. Writing `peek(x -> ...)` and relying on execution order or invocation count to mutate streamed elements can fail, especially with short-circuiting or parallel streams.

Use `map` to transform, `filter` to keep/drop, and `collect` to aggregate per contract.

## 7. Filtering records with nullable fields: two levels of data

Example record:

~~~java
static final class Reading {
    final String group;
    final Integer value;

    Reading(String group, Integer value) {
        this.group = group;
        this.value = value;
    }
}
~~~

Sample data:

~~~text
Reading("math", 10)
null
Reading("math", null)
Reading("science", 0)
Reading(null, 7)
Reading("science", -2)
~~~

Distinguish:

1. **The `Reading` object itself is `null`**.
2. **`Reading` exists, yet `value` is `null`**.
3. **`Reading` exists, yet `group` is `null`**.
4. **`Reading` has `value=0`**, completely distinct from missing.

### 7.1. Extracting valid numeric values

~~~java
List<Integer> values = readings.stream()
        .filter(Objects::nonNull)
        .map(r -> r.value)
        .filter(Objects::nonNull)
        .collect(Collectors.toList());

// [10, 0, 7, -2].
~~~

Notice that the record with `group=null` **still contributes 7**. Whether to exclude it from the **numeric total** is a domain rule; do not drop it automatically by `group`, as the two filters serve different goals.

### 7.2. Grouping by group name: drop null keys if policy permits

~~~java
Map<String, Long> groupCounts = readings.stream()
        .filter(Objects::nonNull)
        .filter(r -> Objects.nonNull(r.group))
        .collect(Collectors.groupingBy(
                r -> r.group, TreeMap::new,
                Collectors.counting()));

// {math=2, science=2}
~~~

This is an illustrative Java 8 snippet needing imports `Map`, `TreeMap`, and `Collectors`. Records with `group=null` or `null` records are excluded from grouping. A `Reading` with `value=null` is still counted because the goal is **record count per group**, not count of records with numeric values.

### 7.3. Grouping only records with valid values? Add an explicit condition

~~~java
Map<String, Long> validCounts = readings.stream()
        .filter(Objects::nonNull)
        .filter(r -> r.group != null && r.value != null)
        .collect(Collectors.groupingBy(
                r -> r.group, TreeMap::new,
                Collectors.counting()));
~~~

On the sample data, `math=1` and `science=2`. `&&` in Java short-circuits, so checking `r.value!=null` runs safely after `r.group!=null`; both fields are checked explicitly.

**Different metrics:** "how many records per group" and "how many records with valid numbers per group" are not the same number.

### 7.4. Avoid NPE when calling `equals`

~~~java
// ANTI-PATTERN if r.group is null:
r.group.equals("math")
~~~

Replace with:

~~~java
"math".equals(r.group)
~~~

when `r` is already non-null, or:

~~~java
Objects.equals(r.group, "math")
~~~

Both are null-safe for the `group` field. Choice depends on readability and domain policy, yet never filter `null` elsewhere and assume every nested reference is now protected.

## 8. Stream terminal operations can still be null-sensitive

### 8.1. `findFirst` and `findAny`

~~~java
// ANTI-PATTERN: first element is null.
Stream.of((String) null, "A").findFirst();
~~~

`Stream.findFirst()` returns `Optional<T>` and throws `NullPointerException` per Javadoc if the selected element is `null`. Therefore, if a stream can contain `null`:

~~~java
Optional<String> first = Stream.of((String) null, "A")
        .filter(Objects::nonNull)
        .findFirst();

// first.get().equals("A") == true.
~~~

With `findAny()`, the selected element can vary with scheduling when the stream has no encounter order; filter `nonNull` beforehand if you must never observe `null`.

### 8.2. `min`/`max` and other terminal collectors

Several terminal operations wrap results in `Optional`, so a `null` element can trigger NPE. For numeric wrapper streams containing `null`, **filter** before invoking `min`, `max`, or primitive numeric reductions.

### 8.3. `Collectors.toList` can retain `null`s

~~~java
List<String> list = Stream.of(
        (String) null, "A").collect(Collectors.toList());

// The list can contain a null element (with Java 8 Collectors.toList).
~~~

The `toList` collector is not a null filter. If policy requires a null-free `List`, add `filter(Objects::nonNull)`.

### 8.4. `groupingBy` when the classifier returns `null`

~~~java
// ANTI-PATTERN in Java 8:
Stream.of("A", (String) null)
        .collect(Collectors.groupingBy(s -> s));
~~~

In Java 8's `Collectors.groupingBy` contract/implementation, a classifier returning `null` throws `NullPointerException`. The standalone program in Section 17 verifies this.

When keys are optional fields, choose one of:

- Drop records with `null` keys **if business rules allow**.
- Or map to a **well-defined sentinel group**, such as `"UNKNOWN"`, ensuring the sentinel cannot collide with real names or using a dedicated key type.
- Never assume that because a `Map` implementation permits `null` keys, `groupingBy` must accept `null` classifier outputs.

### 8.5. `toMap` and `null` values

`Collectors.toMap` often rejects `null` mapped values and enforces rules on **duplicate keys**. Do not expect it to "handle all nulls automatically" on uncleaned records. Filter/validate keys and values first, and supply a merge function when duplicate keys are possible.

## 9. Using `Objects::isNull` to audit data quality

When the task is counting missing entries, preserve source completeness information.

### 9.1. Counting `null`s directly

~~~java
long missing = numbers.stream()
        .filter(Objects::isNull)
        .count();
~~~

This is readable, though a simple `for` loop can be even clearer—especially if you need both the missing count and the present sum in a single pass without traversing twice.

### 9.2. Partitioning missing and present elements

~~~java
Map<Boolean, List<Integer>> buckets = numbers.stream()
        .collect(Collectors.partitioningBy(Objects::isNull));

List<Integer> missingValues = buckets.get(true);
List<Integer> presentValues = buckets.get(false);
~~~

`partitioningBy` splits the stream into two buckets by predicate. **The `true` bucket holds `null` elements**, while the `false` bucket holds present numbers. This retains both groups, though collecting huge streams into RAM requires care.

For our sample input, the `true` bucket holds 2 `null`s and the `false` bucket holds `[0,12,-3,5]`.

### 9.3. Counting partitions without storing all elements

~~~java
Map<Boolean, Long> counts = numbers.stream()
        .collect(Collectors.partitioningBy(
                Objects::isNull, Collectors.counting()));

long missing = counts.get(true);
long present = counts.get(false);
~~~

This counts both groups in a single pass. On large datasets, it avoids allocating two lists in memory. Do not rely on `Map` iteration order for deterministic output; look up keys `true` and `false` explicitly.

### 9.4. Quality signals can matter more than totals

When inspecting a sensor batch, the sum of present samples might look fine while missingness is severe. Report:

- Total observation count.
- Present and missing counts.
- Completeness ratio using the accurate denominator.
- Out-of-range values (negative, over threshold).
- Schema/parse errors separately from valid `null`s.

Never "erase missing-data traces" by keeping only `filter(nonNull)` output if your application needs input-quality auditing.

## 10. Sorting with `null`: remove or retain?

### 10.1. Filter then sort

If you want only present values:

~~~java
List<Integer> sortedPresent = numbers.stream()
        .filter(Objects::nonNull)
        .sorted()
        .collect(Collectors.toList());
~~~

On the sample data, the result is `[-3,0,5,12]`. `null`s are removed and **positions shift**.

### 10.2. Keep `null`s and place them last

If business rules require **preserving element count**, e.g. an input table displaying missing entries at the bottom:

~~~java
List<Integer> input = new ArrayList<>(
        Arrays.asList(3, null, -1, null, 0));

input.sort(Comparator.nullsLast(Comparator.naturalOrder()));

// [-1, 0, 3, null, null].
~~~

This is Java 8, requiring imports `ArrayList` and `Comparator`. `Comparator.nullsFirst` can also place `null`s at the front.

**Data difference:** Sorting with a null-safe comparator **preserves `null`s**, whereas `filter(Objects::nonNull)` removes them from the result.

### 10.3. Never pass `Comparator.naturalOrder` directly when `null` is present

~~~java
// ANTI-PATTERN if input contains null:
input.sort(Comparator.naturalOrder());
~~~

`naturalOrder` does not handle `null`. If you keep `null`s, wrap with `Comparator.nullsFirst`/`nullsLast` around an appropriate comparator.

### 10.4. Null ordering must reflect business meaning

Never silently treat "`null` is smaller than every number" in financial reports or scoreboards unless the domain defines it. Tables often display missing values last, while statistics follow an explicit sample policy.

## 11. `BigDecimal` and money: `null` is not `0.00`

In monetary domains, an unentered amount **does not automatically mean 0**. If missing entries are allowed to be skipped in an aggregate, `Objects::nonNull` works with `BigDecimal`:

~~~java
List<BigDecimal> amounts = Arrays.asList(
        new BigDecimal("1.20"),
        null,
        new BigDecimal("-0.20"),
        new BigDecimal("3.00"));

BigDecimal total = amounts.stream()
        .filter(Objects::nonNull)
        .reduce(BigDecimal.ZERO, BigDecimal::add);

// total.toPlainString().equals("4.00") == true.
~~~

`BigDecimal` preserves decimal arithmetic with explicit scale/rules and avoids `double` addition errors when used properly. However:

- Skipping `null` is right only if **missing entries are permitted to be skipped**.
- If every record requires an amount, **reject `null`** instead of filtering.
- `BigDecimal.ZERO` is the additive identity and **does not prove** at least one element existed.
- Scale and rounding must be defined for complex operations such as averaging amounts.
- Numeric sums alone do not guarantee transaction or ledger correctness.

### 11.1. Treating `null` as `ZERO` can be wrong

~~~java
List<BigDecimal> replaced = amounts.stream()
        .map(a -> a == null ? BigDecimal.ZERO : a)
        .collect(Collectors.toList());
~~~

This is an illustrative Java 8 snippet. It turns a missing-amount record into an amount=0 record. In payment systems, this requires an explicit domain rule, not a shortcut just to avoid NPE.

### 11.2. Empty sum vs. no data

An empty `Stream<BigDecimal>` reduced with `BigDecimal.ZERO` returns `ZERO`. Arithmetically, the identity is valid; statistically, `ZERO` **cannot distinguish** "no samples" from "samples whose sum is 0". When distinction matters, return `presentCount` or a structured result type.

## 12. `Double.NaN` and `Infinity` are not `null`

### 12.1. `Objects.nonNull` does not filter out `NaN`

~~~java
List<Double> samples = Arrays.asList(
        1.5, null, Double.NaN,
        Double.POSITIVE_INFINITY, 2.5);
~~~

After `filter(Objects::nonNull)`, the stream still holds `Double.NaN` and `POSITIVE_INFINITY` because both are valid non-null `Double` objects.

~~~java
double sum = samples.stream()
        .filter(Objects::nonNull)
        .mapToDouble(Double::doubleValue)
        .sum();
~~~

Adding `NaN` propagates `NaN`. If business rules require **finite numbers only**, add a predicate:

~~~java
double finiteSum = samples.stream()
        .filter(Objects::nonNull)
        .filter(Double::isFinite)
        .mapToDouble(Double::doubleValue)
        .sum();

// finiteSum == 4.0.
~~~

`Double.isFinite(double)` has existed since Java 8 and returns `false` for `NaN` and infinities. Passing `Double::isFinite` on `Stream<Double>` unboxes automatically to check the primitive `double`; this compiles and runs on Java 8.

### 12.2. Missing does not mean non-finite

At least three categories must be kept distinct:

- `null`: no `Double` object.
- Non-null yet non-finite: `NaN` / positive infinity / negative infinity.
- Non-null and finite: real values within representable bounds.

If an API returns environmental readings that can contain `NaN`/`Infinity`, null filtering **is not enough**. Specify whether non-finite values are skipped or fail validation.

### 12.3. Floating-point sums are not always decimal-exact

Even after filtering `null` and non-finite values, `double` addition still has binary rounding and parallel summation-order effects. For money or exact decimal numbers, consider `BigDecimal` with explicit scale and rounding rules.

## 13. `Optional`: representing possible absence, not a universal filter

### 13.1. `Optional.ofNullable`

~~~java
Optional<Integer> maybe = Optional.ofNullable(possiblyNull);

Integer result = maybe.orElse(0);
~~~

This is an **illustrative snippet** requiring `possiblyNull` and an `Optional` import. `Optional.ofNullable(null)` returns `Optional.empty()` rather than throwing; it cleanly models a single potentially absent value.

Yet `orElse(0)` still **converts missing to zero at the result layer**. Use it only when domain rules allow, never as an unthinking business default.

### 13.2. `Optional.of` vs. `ofNullable`

~~~java
Optional.of(null);         // Throws NullPointerException.
Optional.ofNullable(null); // Optional.empty().
~~~

`Optional.of` suits cases where the argument is required to be non-null. When `null` is valid, use `ofNullable`.

### 13.3. `Optional.empty` vs. empty `Stream` vs. `Stream` containing `null`

- `Optional.empty()`: a container holding "no value".
- `Stream.empty()`: an empty sequence of elements.
- `Stream.of((String)null)`: a sequence with **one `null` element**.

Never conflate these abstractions when designing APIs.

### 13.4. Java 8 lacks `Stream.ofNullable`

`Stream.ofNullable(value)` was added **after Java 8** (Java 9); it remains supported in current Java, yet **does not compile with `--release 8`**. For Java 8 modules, stick to `filter(Objects::nonNull)` on existing streams or explicit Java 8 idioms.

Avoid pasting Java 17 snippets into a Java 8 build and wondering why the IDE reports "cannot find symbol".

### 13.5. Avoid wrapping every field in `Optional`

`Optional` is great for **nullable return types**, yet putting `Optional` into every field or collection does not solve schema or serialization contracts. If records have multiple missing/invalid/zero states, an explicit domain model and validation contract express intent much better.

## 14. `Objects.requireNonNull` for mandatory data, `Objects.nonNull` for optional data

### 14.1. Mandatory parameters

~~~java
public static int requirePort(Integer port) {
    return Objects.requireNonNull(port, "port is required");
}
~~~

This is a method from the runnable program in Section 17. On `null` port, it throws `NullPointerException` with a clear message; on `port=0`, it returns 0 (because null-checking does not know whether 0 is a valid domain port).

If business logic requires ports between 1 and 65535, write explicit **numeric validation**:

~~~java
if (port == null || port < 1 || port > 65535) {
    throw new IllegalArgumentException("invalid port");
}
~~~

`Objects.requireNonNull` guards against `null`, not numeric range.

### 14.2. Valid missing entries in a pipeline

A logging system storing optional latencies:

~~~java
long latencySum = latencies.stream()
        .filter(Objects::nonNull)
        .mapToLong(Long::longValue)
        .sum();
~~~

This is an **illustrative snippet** with `List<Long> latencies`. There is no reason to throw if missing entries are expected by the domain, though the aggregate should be paired with `sampleCount`/completeness.

### 14.3. Do not confuse throwing with filtering

- `requireNonNull`: **reject** `null` with an exception.
- `filter(Objects::nonNull)`: **skip** `null` elements in the output stream.
- `map(n -> n==null?fallback:n)`: **substitute a fallback value**.
- `partitioningBy(Objects::isNull)`: **classify** missing vs. present.

These four behaviors carry distinct business meanings. Choose the behavior before optimizing syntax.

## 15. Inputs from JDBC, JSON, CSV, and data consistency

### 15.1. Java `Integer` can represent `null`, `int` cannot

A nullable database column can map to `Integer`. Converting directly to `int` either unboxes `null` (throwing NPE) or causes a mapper to apply a hidden default.

When calling JDBC primitive getters like `ResultSet.getInt`, SQL `NULL` typically returns `0` and requires `wasNull()` to tell them apart. This is **critical for arithmetic**: never assume `0` from JDBC always means a real database `0`.

~~~java
int value = rs.getInt("amount");
boolean missing = rs.wasNull();
~~~

This is an **illustrative snippet** assuming a `ResultSet rs`, not standalone code. `wasNull()` must be called immediately after the getter per the JDBC contract.

### 15.2. JSON `null` vs. omitted field

In JSON, a property set to `null` and an **omitted** property can differ under the schema. Many Java mappers apply their own default policies. When receiving DTOs, clarify the states:

~~~text
{"amount": 0}      -> field present and equal to 0
{"amount": null}   -> field present and null
{}                 -> field omitted
~~~

This **illustrative JSON** is not automatically distinguished by a typical DTO mapper unless the model tracks presence explicitly. `Objects.nonNull(amount)` on a DTO inspects only the current reference, not whether the key appeared in the JSON payload.

### 15.3. Empty CSV cells are not automatically `null`

A CSV parser may return `""` for an empty cell rather than `null`. `Objects.nonNull("")` returns `true`. To parse text as numbers, trim, check blankness, parse, and classify errors.

~~~java
String token = "   ";
boolean blank = token.trim().isEmpty(); // true
boolean present = Objects.nonNull(token); // true
~~~

Java 8 lacks `String.isBlank()`; when targeting Java 8, use compatible logic such as `trim()` (note that Unicode whitespace semantics differ slightly from `isBlank` in newer Java).

### 15.4. Filtering does not replace parse validation

`Objects.nonNull("abc")` is `true`, yet `Integer.parseInt("abc")` throws `NumberFormatException`. When APIs receive numeric text, separate `null`, blank, and malformed numbers rather than relying on a single non-null predicate.

### 15.5. Be cautious with untrusted external inputs

For payments, identifiers, or quota limits, "skip invalid entries and proceed" can cause dangerous results. Filter only when the domain explicitly permits incomplete data; otherwise fail validation and report the cause.

## 16. Performance, readability, and parallel processing

### 16.1. Null filtering is cheap, yet pipelines have other costs

`Objects.nonNull` is a single reference check. On small datasets, a plain `for` loop can be easy to debug and competitive in speed; Stream pipelines excel at composing transformations clearly.

~~~java
long sum = 0L;
long missing = 0L;

for (Integer n : numbers) {
    if (n == null) {
        missing++;
    } else {
        sum += n.longValue();
    }
}
~~~

This illustrative Java 8 snippet sums present values and counts missing entries in **a single pass**, avoiding two streams. Use it when reporting both metrics or when performance profiles favor a loop.

### 16.2. Do not claim method references are always faster

`filter(Objects::nonNull)` and `filter(x -> x != null)` have identical logic. JIT compilation, inlining, boxing, allocation, and workload determine speed. Never decide based on un-warmed microbenchmarks. For real hot paths or contention, measure with a proper tool like JMH.

### 16.3. Avoid boxing where possible

If data fits naturally in an `int[]` and **has no missing/nullable concept**, `IntStream` or a primitive loop avoids boxing overhead. If missingness actually exists, choose an explicit representation (wrapper, bitset, optional marker) and consider memory footprint.

Never use a magic number like `-1` as a `null` substitute if `-1` can be a valid value.

### 16.4. Parallel streams do not guarantee correctness over mutable sources

`Objects::nonNull` is a stateless predicate suitable for parallel pipelines. Yet if the backing `List` is modified concurrently by another thread without synchronization, streaming can yield inconsistent data or exceptions. Never assume `parallelStream()` creates a snapshot or thread safety.

### 16.5. Never mutate the source inside `filter`

~~~java
// ANTI-PATTERN: side effects and source interference.
numbers.stream()
        .filter(n -> {
            numbers.remove(n);
            return n != null;
        })
        .count();
~~~

Mutating the source mid-traversal causes exceptions or undefined behavior. Use a pure pipeline producing a new `List`, or use a dedicated mutation API like `removeIf` when in-place mutation is genuinely desired under proper mutability/concurrency control.

### 16.6. Separate filtering from audit persistence

For auditable workflows, retain raw inputs or record the missing count alongside cleaned results. A filtered stream returns a new list of objects without **explaining why records vanished** unless logging or metadata records it.

## 17. Standalone runnable Java 8 program with verified stdout

**`NullFilteringArithmeticDemo.java`** below thoroughly demonstrates:

1. `Objects.isNull`, `Objects.nonNull` on `null` and zero.
2. Filtering `List<Integer>` with two `null`s, computing missing count, total, average, and positive sum.
3. Empty average not faked as zero.
4. Unboxing `null` causing NPE; filtering before unboxing.
5. Cleaning `String`s after null filtering.
6. Filtering `null` records and nullable `value` fields in two stages.
7. Grouping while dropping `null` group keys and counting records.
8. Sorting with `null`s placed last via a null-safe comparator.
9. `BigDecimal` sum with nullable amounts.
10. `Double` finite filter handling `NaN`/`Infinity`.
11. Distinguishing a `Stream` with one `null` from an empty `Stream`.
12. `Objects.requireNonNull` for parameter validation and `Collectors.groupingBy` rejecting `null` keys.

Save as **`NullFilteringArithmeticDemo.java`**:

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class NullFilteringArithmeticDemo {
    static final class Reading {
        final String group;
        final Integer value;

        Reading(String group, Integer value) {
            this.group = group;
            this.value = value;
        }
    }

    static int requirePort(Integer port) {
        return Objects.requireNonNull(port, "port is required");
    }

    public static void main(String[] args) {
        System.out.println("isNull(null) = " + Objects.isNull(null));
        System.out.println("nonNull(null) = " + Objects.nonNull(null));
        System.out.println("nonNull(0) = " + Objects.nonNull(0));

        List<Integer> numbers =
                Arrays.asList(null, 0, 12, null, -3, 5);
        List<Integer> present = numbers.stream()
                .filter(Objects::nonNull)
                .collect(Collectors.toList());
        System.out.println("present = " + present);
        System.out.println("missing count = " + numbers.stream()
                .filter(Objects::isNull).count());
        System.out.println("present count = " + present.size());
        long total = numbers.stream()
                .filter(Objects::nonNull)
                .mapToLong(Integer::longValue)
                .sum();
        System.out.println("sum = " + total);
        OptionalDouble average = numbers.stream()
                .filter(Objects::nonNull)
                .mapToInt(Integer::intValue)
                .average();
        System.out.println("average = " + average.getAsDouble());
        System.out.println("positive sum = " + numbers.stream()
                .filter(Objects::nonNull)
                .filter(n -> n > 0)
                .mapToLong(Integer::longValue).sum());

        List<Integer> onlyMissing = Arrays.asList(null, null);
        OptionalDouble absentAverage = onlyMissing.stream()
                .filter(Objects::nonNull)
                .mapToInt(Integer::intValue)
                .average();
        System.out.println("all missing average present = "
                + absentAverage.isPresent());

        try {
            numbers.stream().mapToInt(Integer::intValue).sum();
            System.out.println("unboxing null rejected = false");
        } catch (NullPointerException expected) {
            System.out.println("unboxing null rejected = true");
        }

        List<String> raw = Arrays.asList(" A ", null, "  ", "B");
        List<String> cleaned = raw.stream()
                .filter(Objects::nonNull)
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .collect(Collectors.toList());
        System.out.println("trimmed nonblank = " + cleaned);

        List<Reading> readings = Arrays.asList(
                new Reading("math", 10),
                null,
                new Reading("math", null),
                new Reading("science", 0),
                new Reading(null, 7),
                new Reading("science", -2));
        List<Integer> values = readings.stream()
                .filter(Objects::nonNull)
                .map(r -> r.value)
                .filter(Objects::nonNull)
                .collect(Collectors.toList());
        System.out.println("nested present values = " + values);
        System.out.println("nested sum = "
                + values.stream().mapToLong(Integer::longValue).sum());
        Map<String, Long> byGroup = readings.stream()
                .filter(Objects::nonNull)
                .filter(r -> Objects.nonNull(r.group))
                .collect(Collectors.groupingBy(
                        r -> r.group, TreeMap::new, Collectors.counting()));
        System.out.println("group counts = " + byGroup);

        List<Integer> withNulls =
                new ArrayList<>(Arrays.asList(3, null, -1, null, 0));
        withNulls.sort(Comparator.nullsLast(Comparator.naturalOrder()));
        System.out.println("sorted with nulls last = " + withNulls);

        List<BigDecimal> amounts = Arrays.asList(
                new BigDecimal("1.20"),
                null,
                new BigDecimal("-0.20"),
                new BigDecimal("3.00"));
        BigDecimal money = amounts.stream()
                .filter(Objects::nonNull)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println("decimal sum = " + money.toPlainString());

        List<Double> samples = Arrays.asList(
                1.5, null, Double.NaN,
                Double.POSITIVE_INFINITY, 2.5);
        System.out.println("numeric finite sum = " + samples.stream()
                .filter(Objects::nonNull)
                .filter(Double::isFinite)
                .mapToDouble(Double::doubleValue).sum());

        System.out.println("one null is an element = "
                + Stream.of((String) null).count());
        System.out.println("zero is kept = " + present.contains(0));
        System.out.println("missing is not zero = "
                + (numbers.stream().filter(Objects::isNull).count() > 0
                   && present.contains(0)));
        System.out.println("valid port = " + requirePort(8080));
        try {
            requirePort(null);
            System.out.println("requireNonNull rejects = false");
        } catch (NullPointerException expected) {
            System.out.println("requireNonNull rejects = true");
        }
        try {
            Stream.of("group", (String) null)
                    .collect(Collectors.groupingBy(s -> s));
            System.out.println("grouping null key rejected = false");
        } catch (NullPointerException expected) {
            System.out.println("grouping null key rejected = true");
        }
        System.out.println("Objects.equals(null,null) = "
                + Objects.equals(null, null));
    }
}
~~~

Compile with a JDK supporting Java 8 target:

~~~bash
javac --release 8 NullFilteringArithmeticDemo.java
java NullFilteringArithmeticDemo
~~~

If using JDK 8 directly, compile with `javac NullFilteringArithmeticDemo.java`. All APIs in the file have existed since Java 8. A newer JDK may emit a warning when targeting Java 8, which is not a logic error in the APIs.

**Verified actual stdout:**

~~~text
isNull(null) = true
nonNull(null) = false
nonNull(0) = true
present = [0, 12, -3, 5]
missing count = 2
present count = 4
sum = 14
average = 3.5
positive sum = 17
all missing average present = false
unboxing null rejected = true
trimmed nonblank = [A, B]
nested present values = [10, 0, 7, -2]
nested sum = 15
group counts = {math=2, science=2}
sorted with nulls last = [-1, 0, 3, null, null]
decimal sum = 4.00
numeric finite sum = 4.0
one null is an element = 1
zero is kept = true
missing is not zero = true
valid port = 8080
requireNonNull rejects = true
grouping null key rejected = true
Objects.equals(null,null) = true
~~~

### 17.1. Why does `nonNull(0)` return `true`?

`0` is a primitive `int`, autoboxed when passed as `Object`. The `Integer` reference is non-null. Zero is present data, not missing.

### 17.2. Why are `total=14` and `average=3.5`?

After dropping two `null`s, the remaining values are `0,12,-3,5`. Sum = 14, sample count = 4, average = 3.5. When all values are `null`, `average()` returns an empty `OptionalDouble`, so the program prints `all missing average present = false`.

### 17.3. Why does unboxing fail without filtering?

`numbers` contains `null`. Calling `Integer::intValue` on `null` throws `NullPointerException`; the code catches it intentionally to demonstrate. This is a tested failure path, not recommended production behavior.

### 17.4. Why is `nested sum=15` while grouping dropped one record?

The value `7` belongs to `Reading(group=null,value=7)`, which has a non-null number and contributes to `10+0+7-2=15`. However, grouping follows a policy of **dropping `null` groups**, counting only `math=2` and `science=2`. These statistics use **two different filter criteria**.

### 17.5. Why does decimal sum print as `4.00`?

`BigDecimal` adds values preserving scale: `1.20-0.20+3.00=4.00`, and `toPlainString()` formats the decimal representation. This does not imply all `BigDecimal` operations select scale automatically for every need; division and rounding require explicit policies.

### 17.6. Why do `NaN`/`Infinity` require a separate filter?

`Objects::nonNull` removes only `null` `Double` objects. `Double::isFinite` removes `NaN`/`Infinity`, leaving `1.5` and `2.5` for a sum of `4.0`. Null filtering does not replace numeric validity checks.

### 17.7. Why does `groupingBy` reject a `null` key?

`Collectors.groupingBy(s -> s)` receives a `null` element and produces a `null` classifier result, so the JDK throws NPE. Filter beforehand or map to an explicit `"unknown"` group if the record must be kept.

### 17.8. The demo is not a benchmark

It verifies API semantics and data edge cases. Do not use it to claim `Stream` is faster than a `for` loop; measure performance with a proper benchmark matching real workloads and data sizes.

## 18. Thirty-five common pitfalls and fixes

### Pitfall 1 — Treating `null` as zero

Wrong domain semantics. **Fix:** distinguish `MISSING` from `0`; do not blindly `orElse(0)` or drop missing entries unless policy allows.

### Pitfall 2 — Thinking `Objects.nonNull(0)` is `false`

Wrong: `0` autoboxes to a non-null `Integer`, returning `true`. **Fix:** to filter out zero, apply numeric predicate `n -> n != 0` after removing `null`.

### Pitfall 3 — Thinking `Objects.nonNull` checks for non-empty `String`

`""` is also non-null. **Fix:** filter `null` first, then `String::trim` and `isEmpty`, or apply Unicode-aware whitespace rules.

### Pitfall 4 — Placing `mapToInt` before the `nonNull` filter

`null` wrappers get unboxed and throw NPE. **Fix:** `filter(Objects::nonNull)` before `mapToInt`/`mapToLong`.

### Pitfall 5 — Filtering the outer object and assuming nested fields are non-null

A non-null `Reading` does not prove `Reading.value` is present. **Fix:** check or filter nested fields at their own level.

### Pitfall 6 — Filtering only before `map` when `map` can return `null`

A mapper can introduce new `null`s. **Fix:** filter again before the next dereferencing step.

### Pitfall 7 — Treating `Objects.isNull` as a general equality check

It only checks nullness, not equality between two objects. **Fix:** use `Objects.equals` for equality.

### Pitfall 8 — Confusing `nonNull` with `requireNonNull`

`nonNull` returns a boolean; `requireNonNull` throws on `null`. **Fix:** choose skipping vs. rejecting per contract.

### Pitfall 9 — Thinking `Stream.filter` mutates the source collection

It does not. **Fix:** collect into a new `List` or use a mutation API when source modification is genuinely intended.

### Pitfall 10 — Thinking `Stream.of((String)null)` is empty

It has one `null` element. **Fix:** use `Stream.empty()` for an empty stream.

### Pitfall 11 — Calling `collection.stream()` on a `null` collection

NPE happens before `filter` can run. **Fix:** validate the collection reference at the boundary or supply an explicit empty default.

### Pitfall 12 — Calling `Stream.of(null)` without checking varargs overload

Can cause overload ambiguity, warnings, or unexpected NPE. **Fix:** cast `(String)null` when intentionally creating a one-element `null` stream, or construct the source cleanly.

### Pitfall 13 — Calling `findFirst`/`findAny` on streams containing `null` without filtering

Throws NPE if `Optional` would receive the selected `null` element. **Fix:** filter `nonNull` before the terminal operation.

### Pitfall 14 — Calling `OptionalDouble.getAsDouble` on an empty stream

No average exists. **Fix:** check `isPresent()` or return `OptionalDouble` to the caller.

### Pitfall 15 — Treating the average of missing values as 0

The statistic is undefined, not automatically zero. **Fix:** preserve `OptionalDouble`/empty state.

### Pitfall 16 — Using `mapToInt` for very large totals

`int` sum can overflow. **Fix:** consider `mapToLong`, `BigDecimal`, or checked arithmetic per actual value range.

### Pitfall 17 — Thinking `mapToLong` eliminates all overflow

`long` still has a 64-bit limit. **Fix:** if totals can exceed `long`, use `BigInteger`/`BigDecimal` or overflow-checked math.

### Pitfall 18 — Using `Objects::nonNull` with `IntStream.filter`

`IntStream` has no `null` and its predicate takes `int`. **Fix:** filter wrapper streams before unboxing; primitive streams use numeric predicates.

### Pitfall 19 — Using `nonNull` to filter out `NaN`/`Infinity`

Both are non-null `Double` references. **Fix:** add `Double::isFinite` if policy requires finite values.

### Pitfall 20 — Using `naturalOrder` to sort a `List` containing `null`

The natural-order comparator is not null-safe. **Fix:** filter `nonNull` or use `Comparator.nullsFirst/nullsLast`.

### Pitfall 21 — Confusing null-preserving sorting with null-removing filtering

The two operations produce different element counts. **Fix:** decide whether positions must be kept or only present samples selected.

### Pitfall 22 — Using `groupingBy` when the classifier can return `null`

Java 8 throws NPE on a `null` classifier key. **Fix:** filter nullable groups or map to an explicit sentinel key per policy.

### Pitfall 23 — Expecting `groupingBy` to automatically ignore `null` values

Grouping does not filter nested fields. **Fix:** decide whether statistics count records or valid numeric entries.

### Pitfall 24 — Using `Collectors.toMap` without managing duplicates or `null`s

Duplicate keys can fail, and `null` mapped values behave unexpectedly. **Fix:** validate, filter, and pass a merge function.

### Pitfall 25 — Thinking `Optional.of(null)` returns empty

It throws NPE. **Fix:** use `Optional.ofNullable` when `null` is valid.

### Pitfall 26 — Using `String.isBlank` in a Java 8 target project

`String.isBlank` exists only in newer Java. **Fix:** use Java 8-compatible checks or intentionally raise the target version.

### Pitfall 27 — Using `Stream.ofNullable` under `--release 8`

This method is Java 9+. **Fix:** use a Java 8 pipeline/filter or compatible idiom.

### Pitfall 28 — Automatically treating empty CSV values as `null`

Parsers may yield empty `String`s. **Fix:** parse/normalize per schema and distinguish `MISSING`, `INVALID`, and `PRESENT`.

### Pitfall 29 — Confusing JDBC `getInt` returning `0` with SQL `NULL`

`getInt` returns `0` for SQL `NULL`, requiring `wasNull()`. **Fix:** use nullable query APIs and explicit domain mapping.

### Pitfall 30 — Skipping missing amounts in invoices without reporting

Dropping `null`-amount transactions silently corrupts totals. **Fix:** reject or accurately track missing records per business rules.

### Pitfall 31 — Using `Double` sum for exact currency

Floating-point rounding can lose minor units. **Fix:** `BigDecimal` with proper scale, rounding, and validation.

### Pitfall 32 — Mutating the source collection inside `filter`

Interfering with a live stream causes errors or nondeterminism. **Fix:** use pure predicates and return a new collection.

### Pitfall 33 — Assuming `parallelStream` makes a source thread-safe

It does not protect a collection modified concurrently. **Fix:** control source lifecycle or use concurrent structures with matching semantics.

### Pitfall 34 — Running multiple terminal operations on a single `Stream`

Streams are single-use. **Fix:** create a new stream from the source or use a single-pass collector.

### Pitfall 35 — Dropping missing entries and losing audit provenance

You lose visibility into how many items were missing per batch. **Fix:** record total/missing/present counts or provenance-preserving results.

## 19. Checklist when designing data-filtering pipelines

Before using `Objects.nonNull`, answer:

1. Can the input stream contain **`null` elements**?
2. Can the collection or source itself be `null`?
3. Does `null` mean missing, invalid, not applicable, or forbidden?
4. Should `null` be **dropped**, **defaulted**, **rejected**, or **classified**?
5. Must element count or timestamp alignment be preserved?
6. Must record counts and missing counts be logged for audit?
7. Is numeric zero a valid value or domain-disallowed?
8. Are negative values permitted?
9. Is the data `Integer`/`Long`/`Double`/`BigDecimal` or numeric `String`s?
10. Is there overflow risk when summing in `int` or `long`?
11. Is average computed over present count or original total count?
12. Does empty data return `OptionalDouble` or `0` per contract?
13. Can a field getter return `null` **after** the outer object passed filtering?
14. Can mappers produce new `null`s?
15. Are `findFirst` or `groupingBy` placed after appropriate null filters?
16. Can the grouping classifier return `null`?
17. Should `null` groups be dropped or mapped to an explicit `Unknown` group?
18. Should sorting drop `null`s or place them first/last?
19. For `double`, can `NaN` and infinities appear?
20. For money, are `BigDecimal` and scale/rounding policies used?
21. Does CSV/JDBC/JSON handling distinguish blank, omitted, `null`, and zero?
22. Can the source collection be mutated concurrently?
23. Is the pipeline stateless and non-interfering?
24. Are you targeting Java 8 or a newer Java release?
25. Has the code been tested for missing, zero, negative, empty, and nested-null cases?

### 19.1. Minimum test matrix

| Case | Expectation |
| --- | --- |
| `Objects.isNull(null)` | `true` |
| `Objects.nonNull(null)` | `false` |
| `Objects.nonNull(0)` | `true` |
| `Objects.nonNull("")` | `true` |
| All-null list | Present stream is empty |
| All-null list | Average is empty, not defaulted to zero |
| List with zero | Zero is retained after `nonNull` filter |
| List with negative numbers | Negatives retained unless filtered numerically |
| List with `null` unboxed directly | NPE |
| Filtered `null` before unboxing | No NPE from `null` elements |
| `null` outer object | Dropped before getter |
| `null` nested field | Dropped by filter after `map` |
| `null` group classifier | Not passed raw to `groupingBy` |
| Sorting with `null`s | Uses null-safe comparator |
| `BigDecimal` with `null` | Never calls `BigDecimal::add` on unhandled `null` |
| `Double.NaN` object | `nonNull` is `true`; filter `isFinite` if needed |
| `Stream.of((String)null)` | `count=1` |
| `Stream.empty()` | `count=0` |
| `requireNonNull(null)` | NPE |
| `Optional.ofNullable(null)` | `Optional.empty` |
| Omitted field in JSON | Not silently equated with explicit `null` |
| JDBC `getInt` on SQL `NULL` | Checks `wasNull` at the right moment |
| Parallel stream on mutable source | Requires explicit concurrency contract |

### 19.2. Additional unit test exercises

Write JUnit tests for pure transformations using controlled input lists:

- All-missing, no-missing, mixed.
- Duplicate zeros and negative numbers.
- `Integer.MIN_VALUE`/`Integer.MAX_VALUE` and sum overflow.
- `Double.NaN`, `Infinity`, `-0.0`.
- `null` record and `null` nested amount/group.
- Grouping with `null` keys before/after filtering.
- Sorting with `nullsFirst`/`nullsLast`.
- Unmodifiable collections and single-use source streams.
- Result objects preserving `count` + `missing` metadata when business rules require it.

Tests must verify **business contracts**, not merely that "the pipeline didn't throw".

## 20. Self-check Q&A

**Question 1.** How do `Objects.nonNull` and `Objects.isNull` differ?

**Answer:** `nonNull` returns `true` when the reference is not `null`; `isNull` returns `true` when the reference is `null`. They are logical opposites.

**Question 2.** Why is `Objects.nonNull(0)` `true`?

**Answer:** Integer `0` is autoboxed to a non-null `Integer` reference. It does not check for numeric zero.

**Question 3.** Is `Objects.nonNull("")` `true`?

**Answer:** Yes. An empty `String` is an object; filtering blank strings requires a separate content predicate.

**Question 4.** Does `Stream.filter(Objects::nonNull)` mutate the source `List`?

**Answer:** No. `filter` creates an intermediate stream; elements are not removed from the source unless other code modifies it.

**Question 5.** Why must you filter before `mapToInt(Integer::intValue)`?

**Answer:** Because a `null` `Integer` cannot be unboxed; unboxing first throws NPE.

**Question 6.** A stream has two `null`s and two zeros; how many elements remain after `nonNull` filtering?

**Answer:** Two zeros; `null`s are removed while zeros remain present.

**Question 7.** How do you count missing elements?

**Answer:** `stream.filter(Objects::isNull).count()` or `Collectors.partitioningBy` as appropriate.

**Question 8.** Can a `String` after `map` be `null` even if inputs were non-null?

**Answer:** Yes, a getter or mapper can return `null`. Filter again at the proper step.

**Question 9.** Can `Objects::nonNull` be passed directly to `IntStream.filter`?

**Answer:** No. `IntStream` contains primitive `int`s with no `null`; `IntPredicate` checks numeric values.

**Question 10.** How many elements does `Stream.of((String)null)` have?

**Answer:** One `null` element, `count=1`, unlike `Stream.empty`.

**Question 11.** What happens when `findFirst()` encounters a selected element that is `null`?

**Answer:** Throws `NullPointerException` per contract because `Optional` cannot hold `null`. Filter beforehand.

**Question 12.** Does `Collectors.groupingBy` accept a classifier returning `null`?

**Answer:** Not in Java 8: it throws `NullPointerException`. Filter or map to a sentinel per policy.

**Question 13.** Why doesn't `Objects.nonNull` remove `NaN`?

**Answer:** `NaN` is a non-null `double`/`Double` value. For finite numbers only, add `Double::isFinite`.

**Question 14.** Does a present sum of zero prove samples existed?

**Answer:** No. Values can cancel to zero or an empty stream can also sum to zero. Track sample count.

**Question 15.** What does `IntStream.average()` return when there are no samples?

**Answer:** `OptionalDouble.empty()`, not a default zero.

**Question 16.** When should you use `Objects.requireNonNull`?

**Answer:** When an input or reference is mandatory and you want fail-fast rejection; distinct from skipping missing items in a `Stream`.

**Question 17.** Should `null` amounts on invoices be skipped automatically?

**Answer:** Not automatically; follow the data contract, typically rejecting or reporting an error so transactions are not lost.

**Question 18.** Does filtering `nonNull` before computing `average` keep the original element count?

**Answer:** No. The denominator is the remaining element count unless the application defines a separate rule.

**Question 19.** How does `Comparator.nullsLast` differ from a `nonNull` filter?

**Answer:** It keeps `null`s and defines their sort position; filtering removes `null`s from the resulting stream.

**Question 20.** What does `Objects.equals(null,null)` return?

**Answer:** `true`, because null-safe equality treats two `null` references as equal.

**Question 21.** What does `Optional.ofNullable(null)` return?

**Answer:** `Optional.empty`, unlike `Optional.of(null)` which throws NPE.

**Question 22.** Does Java 8 have `Stream.ofNullable` and `String.isBlank`?

**Answer:** No. Those are newer Java APIs; when targeting Java 8, use the corresponding available patterns.

**Question 23.** Should you choose a loop or a `Stream` to compute sum and missing count?

**Answer:** Choose whichever is clearest, correct, and efficient for your workload; a loop computes both in one pass, while Stream pipelines compose transformations cleanly. Measure if performance matters.

**Question 24.** Does `filter(Objects::nonNull)` guarantee all external inputs are valid?

**Answer:** No. It only removes `null` references; schema, numeric range, parse errors, `NaN`/`Infinity`, and business validation are separate steps.

## 21. Summary

- **`Objects.isNull(x)` checks for `null`; `Objects.nonNull(x)` checks for non-null.** These Java 8 methods remain widely used today; Javadoc designed them as predicates for `Stream.filter`.
- **`null` is not zero**, not an empty `String`, and not `NaN`/`Infinity`. Clarify domain meaning before skipping, defaulting, or rejecting.
- **Filter `null`s before unboxing**: `stream.filter(Objects::nonNull).mapToLong(Integer::longValue)` avoids NPE from `null` `Integer`s.
- **Filter at multiple levels for nested data**: a non-null outer object does not guarantee non-null fields or getters; mappers can also return `null`.
- **Do not skew statistics**: sums and averages must share the same sample policy; an empty average is `OptionalDouble.empty`, not a default `0`.
- **Terminal operations and collectors have their own rules**: `findFirst` and `groupingBy` reject `null` in certain cases; sorting uses `Comparator.nullsFirst/nullsLast` when keeping `null`s.
- **Advanced numeric concerns still require control**: `int`/`long` overflow, `BigDecimal` scale/rounding, and `Double.NaN`/`Infinity` are orthogonal to null filtering.
- **`Objects.requireNonNull` fails fast on mandatory inputs**, `Objects.nonNull` selects present elements, and `Objects.isNull` counts missing ones.
- **Stream pipelines should be stateless and non-interfering** and do not make mutable sources thread-safe; benchmark performance on actual workloads.
- **The Java 8 program compiled and ran verified**, covering missing, zero, unboxing, nested fields, grouping, sorting, `BigDecimal`, and finite `double` cases.

### Official reference documentation

- [Oracle Java SE 8 — Objects](https://docs.oracle.com/javase/8/docs/api/java/util/Objects.html)
- [Oracle Java SE 26 — Objects, `isNull` and `nonNull`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html)
- [Oracle Java SE 8 — Stream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Stream.html)
- [Oracle Java SE 8 — Collectors](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Collectors.html)
- [Oracle Java SE 8 — IntStream](https://docs.oracle.com/javase/8/docs/api/java.base/java/util/stream/IntStream.html)
- [Oracle Java SE 8 — Comparator](https://docs.oracle.com/javase/8/docs/api/java/util/Comparator.html)
- [Oracle Java SE 8 — Optional and OptionalDouble](https://docs.oracle.com/javase/8/docs/api/java/util/OptionalDouble.html)
- [Oracle Java SE 8 — BigDecimal](https://docs.oracle.com/javase/8/docs/api/java.math/BigDecimal.html)
- [Oracle Java SE 8 — Double.isFinite](https://docs.oracle.com/javase/8/docs/api/java/lang/Double.html)
- [Oracle Java SE 8 — ResultSet.wasNull](https://docs.oracle.com/javase/8/docs/api/java/sql/ResultSet.html)

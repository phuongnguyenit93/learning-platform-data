# Numeric Summary Statistics in Java Stream

**Topic:** Java 8 → Basic Collectors → Numeric summary statistics.

When processing a list of orders, sensor readings, or HR records, we often need to answer all at once: **how many values are there, what is their sum, what are the minimum/maximum, and what is the average?** Java provides collectors and summary statistics objects to obtain these five metrics in **a single Stream collection pass**. These APIs were introduced in Java 8 and remain useful in current Java releases.

This lesson uses standalone **Java 17+** examples; the core Stream/Collector APIs taught still apply to modern Java. Example conveniences such as **List.of** (Java 9+) and **record** (Java 16+) are used to keep code concise and readable.

## 1. Goals and Nature of Summary Statistics

After this lesson, you will be able to:

1. Choose the right **Collectors.summarizingInt**, **summarizingLong**, or **summarizingDouble** for the data type.
2. Accurately extract **count**, **sum**, **min**, **max**, and **average** via **getCount()**, **getSum()**, **getMin()**, **getMax()**, and **getAverage()**.
3. Distinguish **Stream<T>.collect(Collectors.summarizing...)** from **IntStream/LongStream/DoubleStream.summaryStatistics()**.
4. Properly handle **empty Streams**, especially min/max sentinels and a 0 average.
5. Combine summary statistics with **groupingBy** or **partitioningBy** for per-group statistics.
6. Understand **integer overflow** limits, **double precision error**, **NaN/Infinity** values, and how to use the collectors under parallel execution.

**Summary statistics** are aggregated metrics from a set of numeric values. In the Java library, the three result classes only collect basic descriptive statistics, not a full statistical suite: they **do not natively provide variance, standard deviation, median, percentiles, or weighted averages**.

A typical pipeline:

~~~java
IntSummaryStatistics stats = people.stream()
        .collect(Collectors.summarizingInt(Person::age));
~~~

This is an **illustrative snippet**: assume **people** has type **List<Person>**, **Person** has an **age()** method, and **java.util.IntSummaryStatistics** plus **java.util.stream.Collectors** are imported. **collect(...)** is the terminal operation; the collector provides how to create the result object, feed each value, and combine parts when needed.

## 2. Three Basic Collectors and Result Types

| Collector | Required Mapper | Returned Object | Suitable Data |
|---|---|---|---|
| **Collectors.summarizingInt(mapper)** | **ToIntFunction<T>** returning **int** | **IntSummaryStatistics** | Age, quantity, integer scores, occurrence counts |
| **Collectors.summarizingLong(mapper)** | **ToLongFunction<T>** returning **long** | **LongSummaryStatistics** | Numeric timestamps, totals in smallest currency units, large integers |
| **Collectors.summarizingDouble(mapper)** | **ToDoubleFunction<T>** returning **double** | **DoubleSummaryStatistics** | Measurements, durations, ratios, or ratings with decimal parts |

A **Mapper** is a function extracting a numeric value from each source element, such as **Product::units** or **person -> person.salaryCents()**. When passing objects into **Stream<T>.collect(...)**, the collector applies the mapper and records each generated value.

Three common calls:

~~~java
// Assume List<Product> products already has data; Product is a suitable type.
IntSummaryStatistics units = products.stream()
        .collect(Collectors.summarizingInt(Product::units));

LongSummaryStatistics cents = products.stream()
        .collect(Collectors.summarizingLong(Product::revenueCents));

DoubleSummaryStatistics ratings = products.stream()
        .collect(Collectors.summarizingDouble(Product::rating));
~~~

These snippets only illustrate API usage; a complete program with the **Product** class, imports, and verifiable output is in section 4.

**Choose the collector by the numeric type returned after mapping, not by the property name.** If the value is originally a **long**, do not cast it down to **int** just to use **summarizingInt()**, because narrowing casts can lose high-order bits. If the input represents decimal money requiring exact arithmetic, check the numeric limitations section instead of hastily converting to **double**.

## 3. Five Measurements in One Result

**IntSummaryStatistics**, **LongSummaryStatistics**, and **DoubleSummaryStatistics** all provide:

| Method | Meaning | Return Type |
|---|---|---|
| **getCount()** | Number of recorded values | **long** in all three classes |
| **getSum()** | Sum of values | **long** for IntSummaryStatistics; **long** for LongSummaryStatistics; **double** for DoubleSummaryStatistics |
| **getMin()** | Minimum value | **int**, **long**, or **double** respectively |
| **getMax()** | Maximum value | **int**, **long**, or **double** respectively |
| **getAverage()** | Arithmetic mean of the values | **double** in all three classes |

Given values **2, 4, 6**, the result is:

~~~text
count = 3
sum = 12
min = 2
max = 6
average = 4.0
~~~

**Very easily overlooked detail:** **IntSummaryStatistics.getSum() returns long**, capable of representing sums larger than the **int** limit. By contrast, **IntStream.sum() returns int**, and **Collectors.summingInt(...) returns Integer**; those two return only an `int` sum and can overflow on large totals. **IntSummaryStatistics** itself still does not perform overflow checks on **long getSum()** or **long getCount()**.

With **LongSummaryStatistics**, the sum is already **long** and can still overflow if the total exceeds **long** range. With **DoubleSummaryStatistics**, the sum and average are **double**, and therefore subject to floating-point representation error.

### Does getAverage() Lose the Fractional Part?

**getAverage()** returns **double** even when input values are **int** or **long**. For example, with **1** and **2**, the average is **1.5**, not truncated by integer division to **1**. Still, the average uses floating-point arithmetic: it does not guarantee exact representation of every fraction or very large **long** integers.

**getCount()** counts the number of values that actually reach the collector **after `filter`/`flatMap` operations run**. It does not inherently equal the initial element count, distinct element count, or pre-filter record count.

## 4. Complete Java 17+ Example: Summarizing All Three Types

Save the following code to **NumericSummaryDemo.java**:

~~~java
import java.util.DoubleSummaryStatistics;
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.LongSummaryStatistics;
import java.util.Map;
import java.util.stream.Collectors;

public class NumericSummaryDemo {
    record Product(
            String category,
            int units,
            long revenueCents,
            double rating) {}

    public static void main(String[] args) {
        List<Product> products = List.of(
                new Product("books", 2, 1200, 4.5),
                new Product("books", 4, 2400, 3.5),
                new Product("tools", 6, 7500, 4.0)
        );

        IntSummaryStatistics units = products.stream()
                .collect(Collectors.summarizingInt(Product::units));

        LongSummaryStatistics revenue = products.stream()
                .collect(Collectors.summarizingLong(Product::revenueCents));

        DoubleSummaryStatistics ratings = products.stream()
                .collect(Collectors.summarizingDouble(Product::rating));

        System.out.println("units: count=" + units.getCount()
                + ", sum=" + units.getSum()
                + ", min=" + units.getMin()
                + ", max=" + units.getMax()
                + ", avg=" + units.getAverage());

        System.out.println("revenue: count=" + revenue.getCount()
                + ", sum=" + revenue.getSum()
                + ", min=" + revenue.getMin()
                + ", max=" + revenue.getMax()
                + ", avg=" + revenue.getAverage());

        System.out.println("rating: count=" + ratings.getCount()
                + ", sum=" + ratings.getSum()
                + ", min=" + ratings.getMin()
                + ", max=" + ratings.getMax()
                + ", avg=" + ratings.getAverage());

        Map<String, LongSummaryStatistics> byCategory =
                products.stream().collect(
                        Collectors.groupingBy(
                                Product::category,
                                Collectors.summarizingLong(Product::revenueCents)
                        )
                );

        System.out.println("books: count="
                + byCategory.get("books").getCount()
                + ", sum=" + byCategory.get("books").getSum());

        System.out.println("tools: count="
                + byCategory.get("tools").getCount()
                + ", sum=" + byCategory.get("tools").getSum());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 NumericSummaryDemo.java
java NumericSummaryDemo
~~~

**Stdout:**

~~~text
units: count=3, sum=12, min=2, max=6, avg=4.0
revenue: count=3, sum=11100, min=1200, max=7500, avg=3700.0
rating: count=3, sum=12.0, min=3.5, max=4.5, avg=4.0
books: count=2, sum=3600
tools: count=1, sum=7500
~~~

**Explanation:**

- All three collectors process **three records**, with each collector extracting a different property.
- **units** records **2, 4, 6**, giving sum **12** and average **4.0**.
- **revenue** uses **long** in cents: sum **1200 + 2400 + 7500 = 11100**, average **3700.0 cents**.
- **ratings** uses **double** to summarize **4.5, 3.5, 4.0**.
- **groupingBy(...)** creates a map assigning each **category** key its own **LongSummaryStatistics**. The **books** group has two records totaling **3600 cents**; the **tools** group has one record totaling **7500 cents**.
- The program accesses results by explicit group name, because **the iteration order of the map returned by groupingBy is not guaranteed**. Do not depend on the print order of **Map.toString()**.

All three separate collection pipelines in the example create a **new stream()**. After each **collect(...)** terminal operation, the Stream is consumed and must not be reused.

## 5. Primitive Stream.summaryStatistics(): An Alternative

If the pipeline has already switched to primitive numeric streams, call **summaryStatistics()** directly:

~~~java
// Illustrative snippet; products and Product as in the program above.
IntSummaryStatistics units = products.stream()
        .mapToInt(Product::units)
        .summaryStatistics();

LongSummaryStatistics revenue = products.stream()
        .mapToLong(Product::revenueCents)
        .summaryStatistics();

DoubleSummaryStatistics ratings = products.stream()
        .mapToDouble(Product::rating)
        .summaryStatistics();
~~~

**IntStream.summaryStatistics()**, **LongStream.summaryStatistics()**, and **DoubleStream.summaryStatistics()** are all terminal operations returning the three corresponding summary object types.

Comparing two ways to write the same property aggregation:

~~~java
// A: Object Stream + Collector
IntSummaryStatistics a = products.stream()
        .collect(Collectors.summarizingInt(Product::units));

// B: primitive stream + summaryStatistics
IntSummaryStatistics b = products.stream()
        .mapToInt(Product::units)
        .summaryStatistics();
~~~

With the same source and mapper, both ways carry the same statistical meaning. Choose **A** when you need a **Collector** as a downstream of **groupingBy**, **partitioningBy**, or another combined collection. Choose **B** when the pipeline is already operating on **IntStream/LongStream/DoubleStream** or when you want to chain primitive operations.

**Note:** If you only need **a single metric**, such as sum or average, specialized terminal operations like **sum()** or **average()** express intent more directly. There is no need to allocate a summary statistics object just to read one field.

## 6. Empty Sets: No Data Does Not Mean min/max Equals 0

When the input has zero elements, statistics objects are still created, containing special initial values:

| Result on Empty Set | IntSummaryStatistics | LongSummaryStatistics | DoubleSummaryStatistics |
|---|---|---|---|
| **getCount()** | 0L | 0L | 0L |
| **getSum()** | 0L | 0L | 0.0 |
| **getAverage()** | 0.0 | 0.0 | 0.0 |
| **getMin()** | **Integer.MAX_VALUE** | **Long.MAX_VALUE** | **Double.POSITIVE_INFINITY** |
| **getMax()** | **Integer.MIN_VALUE** | **Long.MIN_VALUE** | **Double.NEGATIVE_INFINITY** |

A **sentinel** is a technical initial value representing "no elements recorded yet"; it is **not a business-meaningful min/max result**. In particular, **0.0** from **getAverage()** on an empty set does not prove the true mean is 0: two completely different situations yield the same number 0.

Safe pattern:

~~~java
IntSummaryStatistics stats = values.stream()
        .mapToInt(Integer::intValue)
        .summaryStatistics();

// values is assumed to have type List<Integer> and contain no nulls.
if (stats.getCount() == 0) {
    System.out.println("No data to summarize");
} else {
    System.out.println("Min = " + stats.getMin());
    System.out.println("Max = " + stats.getMax());
    System.out.println("Average = " + stats.getAverage());
}
~~~

This is an illustrative snippet with an externally declared **values** source variable. Use **getCount() == 0** to check for emptiness; **do not check getMin() == Integer.MAX_VALUE**, because **Integer.MAX_VALUE** can also be a valid input value.

### Distinguishing from Optional Returned by min(), max(), average()

Primitive Streams provide terminal operations:

~~~java
java.util.OptionalInt min =
        java.util.stream.IntStream.empty().min();

java.util.OptionalInt max =
        java.util.stream.IntStream.empty().max();

java.util.OptionalDouble avg =
        java.util.stream.IntStream.empty().average();
~~~

These return **OptionalInt.empty()**, **OptionalInt.empty()**, and **OptionalDouble.empty()** respectively, instead of sentinels or a 0 average. This can be a clearer choice if you only need one metric and must distinguish "no data" from "value 0".

**Collectors.averagingInt(...)** and similar averaging collectors return **Double**, yielding **0.0** when empty. You must track element count independently if you need to know whether the set was empty.

## 7. Complete Runnable Example: Empty Data, Overflow, and NaN

Save as **SummaryEdgeCases.java**:

~~~java
import java.util.DoubleSummaryStatistics;
import java.util.IntSummaryStatistics;
import java.util.LongSummaryStatistics;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class SummaryEdgeCases {
    public static void main(String[] args) {
        IntSummaryStatistics empty =
                IntStream.empty().summaryStatistics();

        System.out.println("empty: count=" + empty.getCount()
                + ", sum=" + empty.getSum()
                + ", min=" + empty.getMin()
                + ", max=" + empty.getMax()
                + ", avg=" + empty.getAverage());

        int narrowSum = IntStream.of(Integer.MAX_VALUE, 1).sum();
        long widerSum = IntStream.of(Integer.MAX_VALUE, 1)
                .summaryStatistics()
                .getSum();

        System.out.println("sumInt=" + narrowSum);
        System.out.println("statsInt=" + widerSum);

        LongSummaryStatistics overflowLong =
                LongStream.of(Long.MAX_VALUE, 1L).summaryStatistics();

        System.out.println("statsLong=" + overflowLong.getSum());

        DoubleSummaryStatistics emptyDouble =
                DoubleStream.empty().summaryStatistics();

        System.out.println("emptyDouble: min=" + emptyDouble.getMin()
                + ", max=" + emptyDouble.getMax()
                + ", avg=" + emptyDouble.getAverage());

        DoubleSummaryStatistics withNaN =
                DoubleStream.of(2.0, Double.NaN).summaryStatistics();

        System.out.println("nanDouble: min=" + withNaN.getMin()
                + ", max=" + withNaN.getMax()
                + ", sum=" + withNaN.getSum());
    }
}
~~~

~~~bash
javac -encoding UTF-8 SummaryEdgeCases.java
java SummaryEdgeCases
~~~

**Stdout:**

~~~text
empty: count=0, sum=0, min=2147483647, max=-2147483648, avg=0.0
sumInt=-2147483648
statsInt=2147483648
statsLong=-9223372036854775808
emptyDouble: min=Infinity, max=-Infinity, avg=0.0
nanDouble: min=NaN, max=NaN, sum=NaN
~~~

**Key points:**

1. **summaryStatistics()** on an empty stream returns an object with initial values, not **Optional.empty()**.
2. **IntStream.sum()** can overflow in **int**. **IntSummaryStatistics.getSum()** sums and returns **long**, so these two integers still sum correctly to **2,147,483,648**.
3. **LongSummaryStatistics** can still overflow **long**, with **Long.MAX_VALUE + 1** wrapping around to **Long.MIN_VALUE**. It does not throw an exception automatically.
4. **DoubleSummaryStatistics** uses infinities as empty min/max sentinels; they must never be displayed as real measurements.
5. When a **NaN** element is present, double statistics for sum, min, and max also become **NaN** per the API contract.

The computations in the program were verified on a current JDK; the code uses only APIs valid for Java 17+.

## 8. Using Summary Statistics as a Downstream Collector

Composability with **groupingBy(...)** is the standout advantage of **Collectors.summarizing...** over terminal operations limited to primitive streams.

### 8.1. groupingBy: Per-Group Statistics

General shape:

~~~java
Map<Key, IntSummaryStatistics> result = source.stream()
        .collect(Collectors.groupingBy(
                item -> /* select group key */,
                Collectors.summarizingInt(item -> /* int value */)
        ));
~~~

The lines above are an **illustrative template** and do not compile standalone because **Key**, **source**, and the mappers are undefined. In the complete program in section 4, the **books** and **tools** groups returned a map holding a dedicated **LongSummaryStatistics** for each group.

Things to keep in mind:

- Each group has its own **count/sum/min/max/average** across **elements belonging to that group**.
- **If no elements match a given key**, there is usually **no entry** for that key in the **groupingBy** result. Hence **map.get(key)** can return **null**; check existence before calling getters.
- **getCount()** is the group's element count **after filtering**. For instance, if invalid orders were filtered out before grouping, those orders are excluded from statistics.
- Map key order is not guaranteed by **groupingBy**. To display in order, sort entries or choose an appropriate ordered map as required.
- The classifier output in **groupingBy** should not be **null**; sanitize or assign a missing-value group beforehand.

### 8.2. partitioningBy: Two true/false Groups

**partitioningBy(predicate, downstream)** splits the source by a boolean condition and always contains **both keys** **true** and **false**, even when one group has no elements. The downstream result for an empty group is an empty statistics object with **count=0**.

~~~java
// Assume products and Product are already declared as in section 4.
Map<Boolean, IntSummaryStatistics> byLargeOrder =
        products.stream().collect(
                Collectors.partitioningBy(
                        product -> product.units() >= 10,
                        Collectors.summarizingInt(Product::units)
                )
        );

// byLargeOrder.get(true).getCount() == 0
// byLargeOrder.get(false).getSum() == 12
~~~

Here all products have fewer than 10 units. The **true** branch still exists with count 0. Therefore, when reading **min/max/average** from that branch, apply the emptiness check rule from section 6.

### 8.3. When Do You Need a Custom Collector?

When you only need the five basic metrics on a single numeric value, built-in collectors are the simplest option. If you need **weighted average, median, percentiles, standard deviation, or exact decimal summation with BigDecimal**, you must design a suitable aggregation; do not assume built-in **getAverage()** or **getSum()** methods cover everything.

## 9. Arithmetic Limits and Precision

### 9.1. IntSummaryStatistics Has a long Sum, Not Arbitrary-Precision Integers

**IntSummaryStatistics.getSum()** is a **long**, so a sequence of **int** values whose total exceeds **Integer.MAX_VALUE** can still be summed accurately. However, if the mathematical sum exceeds **Long.MAX_VALUE** or falls below **Long.MIN_VALUE**, standard **long** addition still overflows.

**LongSummaryStatistics.getSum()** carries the same risk. The statistics classes do not offer **checked arithmetic** mode. If an exact sum is mandatory and the value domain can be enormous:

- Estimate upper/lower sum bounds from element count and per-value bounds.
- Use **Math.addExact(...)** in an aggregation designed to detect overflow, or **BigInteger** to represent integer sums beyond **long**.
- For monetary amounts in a fixed smallest unit, **long** representing cents can work when bounds are guaranteed; when exact decimals or larger ranges are needed, use **BigDecimal** with defined rounding rules.

Distinguish **getSum()** on summary statistics from **sum()** terminal operations on primitive streams; they have different return types for **int**.

### 9.2. DoubleSummaryStatistics Provides Approximate Floating-Point Statistics

IEEE 754 **double** cannot represent every decimal number exactly, such as **0.1**. When summing many values, addition order can affect rounding error. **DoubleSummaryStatistics.getSum()** may use **compensated summation** or other techniques to reduce error; summation order is not fixed by the specification, so sums and averages **are not guaranteed to be exact or bitwise identical across all execution strategies**.

Scenario to avoid:

~~~java
// Do not choose double for money sums requiring cent-level precision.
DoubleSummaryStatistics money = java.util.stream.DoubleStream
        .of(0.1, 0.2)
        .summaryStatistics();

// Decimal numbers can suffer representation error;
// do not rely on checking money.getSum() == 0.3 for financial logic.
~~~

This illustrates **numeric type risk**, not a claim about an exact bit pattern of **DoubleSummaryStatistics.getSum()** on every JDK. When inputs represent decimal currency, keep values as **BigDecimal** or smallest integer units to avoid depending on floating-point addition.

### 9.3. NaN, Infinity, -0.0, and +0.0

For **DoubleSummaryStatistics**:

- **NaN** in the data can turn **getSum()**, **getMin()**, and **getMax()** into **NaN**.
- **Infinity/-Infinity** values or floating-point overflow can turn the sum infinite or **NaN**; the average may also become non-finite.
- For min/max, **-0.0 is considered less than +0.0**, even though the numeric operator **-0.0 == +0.0** evaluates to **true**.
- An empty set returns infinities as min/max sentinels, unlike data that genuinely contains infinity. **getCount()** distinguishes empty sets.

If the system only accepts finite measurements, **validate** with **Double.isFinite(value)** before collecting. Only **filter out** NaN/Infinity when business rules truly permit dropping data; systems requiring data integrity may need to reject invalid records rather than silently skipping them.

~~~java
// Assume measurements has type List<Double> and non-null elements.
DoubleSummaryStatistics finiteOnly = measurements.stream()
        .mapToDouble(Double::doubleValue)
        .filter(Double::isFinite)
        .summaryStatistics();
~~~

This is an illustrative snippet; the result only summarizes **the remaining finite values**, so **getCount()** does not necessarily equal the source element count.

### 9.4. Weighted Average Differs from getAverage()

**getAverage()** computes the simple arithmetic mean of **each value returned by the mapper**. For instance, scores from two exercises with weights 1 and 3 will not be computed correctly by calling **summarizingDouble(Exercise::score).getAverage()**.

A weighted average must be defined explicitly:

~~~text
weightedAverage = sum(score × weight) / sum(weight)
~~~

Decide on numeric types, summation, and handling zero total weight. For exact decimal results, use **BigDecimal** and an appropriate **RoundingMode**; for measurements with tolerance, **double** with error-checking policies may suffice. Built-in summary statistics do not directly support weights.

## 10. Collectors, Mutability, and Parallel Streams

The three statistics classes are **mutable**: **accept(value)** adds a value to the statistics and **combine(other)** merges two states. This powers how collectors accumulate and combine results.

~~~java
IntSummaryStatistics stats = new IntSummaryStatistics();
stats.accept(2);
stats.accept(4);
// count=2, sum=6, min=2, max=4, average=3.0
~~~

**Do not share a single IntSummaryStatistics/LongSummaryStatistics/DoubleSummaryStatistics across multiple threads calling accept/combine** without synchronization: the classes themselves are **not thread-safe**. However, **Collectors.summarizingInt/Long/Double are safe to use in parallelStream().collect(...)** because the collection framework isolates local states and combines results per the Stream contract.

~~~java
// Illustrative snippet; products and Product as in section 4.
IntSummaryStatistics parallelStats = products.parallelStream()
        .collect(Collectors.summarizingInt(Product::units));
~~~

Key principles:

- Write **pure** mappers without updating external totals or mutating source data.
- Do not assume the collector runs the mapper in order or on the same thread in a parallel stream.
- For non-overflowing integers, sum/min/max statistics over the same values are normally deterministic. For **double**, combination order can affect **getSum/getAverage**.
- Parallel does not automatically mean faster. Splitting/combining overhead can exceed the benefit on small datasets.
- A returned statistics object is mutable; if the application caches or shares it, manage mutation rights and concurrent access like any mutable object.

## 11. Missing Data, Wrong Types, and Testing

### 11.1. Mapper Receiving null

These collectors use primitive mappers **ToIntFunction/ToLongFunction/ToDoubleFunction**. Attempting to unbox a **null** **Integer**, **Long**, or **Double** can throw **NullPointerException**.

Example:

~~~java
// Illustrative snippet runnable with imports java.util.*,
// java.util.stream.*; kept concise to highlight null handling.
List<Integer> values = java.util.Arrays.asList(2, null, 4);

IntSummaryStatistics stats = values.stream()
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.summarizingInt(
                Integer::intValue
        ));

// stats.getCount() == 2; stats.getSum() == 6
~~~

**Filtering null means excluding records from the statistics.** Decide upfront whether null is invalid data that must fail, a missing value to omit, or 0 by business rule. Do not arbitrarily turn all nulls into 0.

### 11.2. What to Test

For code using summary statistics, test per requirements while covering these data categories:

1. **Empty** source and **single-element** source.
2. **Negative, 0, and positive** values, and extremes **MIN_VALUE/MAX_VALUE**.
3. **int** sums that may exceed `int` range and **long** sums that may overflow.
4. **NaN, Infinity**, very large/very small floating-point numbers if possible in input.
5. Multiple **groups**, a missing group, and an empty branch in **partitioningBy**.
6. **null** in the source or mapper property, along with the handling policy.
7. Sequential and parallel execution if business logic actually uses parallel, especially with tolerance checks on **double** sums.

**Do not assert on the entire `stats.toString()` string**, as its exact formatting is not promised by the API to remain identical across versions. Assert individual getters and, for **double**, use an appropriate tolerance when bitwise exactness is not required.

## 12. Quick API Selection by Requirement

| Business Question | Suitable API | What to Keep in Mind |
|---|---|---|
| Need **count/sum/min/max/average** of an int property | **Collectors.summarizingInt** or **IntStream.summaryStatistics()** | **getSum() is long**; empty min/max are sentinels |
| Need five metrics of a long property | **Collectors.summarizingLong** or **LongStream.summaryStatistics()** | sum can overflow long |
| Need five metrics of a double property | **Collectors.summarizingDouble** or **DoubleStream.summaryStatistics()** | precision error, NaN/Infinity, and addition order |
| Need statistics **by group** | **groupingBy(key, summarizing...)** | absent groups may have no key |
| Need statistics **across two boolean branches** | **partitioningBy(predicate, summarizing...)** | empty branch still has stats with count 0 |
| Only need **average** of a primitive stream | **IntStream/LongStream/DoubleStream.average()** | returns **OptionalDouble** to represent empty data |
| Only need **sum** | **sum()** or **Collectors.summing...** | check numeric bounds, return type, and precision |
| Money/decimal totals needing exactness | **BigDecimal** or long in smallest unit, with suitable reduction | do not convert to double just to use summarizingDouble |
| Need median/variance/percentile/weighted average | Dedicated algorithm/collector | Not built into the three basic summary statistics |

## 13. Exercises with Answers

Given the list:

~~~java
List<Integer> values = List.of(4, 8, 12);
~~~

Assume **java.util.List**, **java.util.IntSummaryStatistics**, and **java.util.stream.Collectors** are imported.

**Question 1.** For **values.stream().collect(Collectors.summarizingInt(Integer::intValue))**, what do the five getters return?

**Question 2.** If **filter(x -> x > 10)** is added before collect, how do **getCount()**, **getSum()**, and **getAverage()** change?

**Question 3.** With **values.stream().filter(x -> x < 0)** followed by summarizingInt, should **getMin()** be displayed as a valid minimum value?

**Question 4.** What is the result of **IntStream.of(Integer.MAX_VALUE, 1).summaryStatistics().getSum()**, and how does it differ from **IntStream.of(Integer.MAX_VALUE, 1).sum()**?

**Question 5.** When grouping orders by **category**, which API gives each group count/sum/min/max/average of **long revenueCents**?

**Question 6.** If the data contains **Double.NaN**, is **getCount() == 0** true, and should you rely on **getMin()** to identify valid records?

**Answers:**

1. **count=3, sum=24, min=4, max=12, average=8.0**.
2. Only **12** remains, so **count=1, sum=12, average=12.0**.
3. **No.** Empty stats has **count=0** and **getMin() == Integer.MAX_VALUE**, which is a sentinel rather than the minimum of an observed set.
4. **getSum() == 2147483648L** because IntSummaryStatistics uses a **long** sum; **IntStream.sum() == -2147483648** because **int** addition and result overflow.
5. **Collectors.groupingBy(Order::category, Collectors.summarizingLong(Order::revenueCents))**, assuming **Order** has those two accessors.
6. **No:** a **NaN** element still increments count as an input value. Double stats can return **NaN** for min/max/sum. Define a policy for non-finite data and check with **Double.isNaN/Double.isFinite** as appropriate.

## 14. Summary and Reference Documentation

**Summary statistics** let you obtain **five common metrics in a single Stream collection pass**, for **int**, **long**, and **double** numeric types. If there is one rule to remember, it is: **always check getCount() before interpreting min/max/average on a potentially empty source**, and check **numeric type limits** before using results in business logic. When grouping data, **Collectors.summarizing...** is very useful as a downstream collector in **groupingBy/partitioningBy**.

Oracle API documentation (Java SE 26, current API contracts):

- [Collectors.summarizingInt/Long/Double](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [IntSummaryStatistics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/IntSummaryStatistics.html)
- [LongSummaryStatistics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/LongSummaryStatistics.html)
- [DoubleSummaryStatistics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/DoubleSummaryStatistics.html)
- [IntStream.summaryStatistics()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html)
- [LongStream.summaryStatistics()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/LongStream.html)
- [DoubleStream.summaryStatistics()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/DoubleStream.html)

# `mapToInt`, `mapToLong`, and `mapToDouble` in Java Streams

## 1. Learning Objectives

When processing data with Streams, we often start with a **`Stream<T>`** containing objects such as `Product`, `Order`, `String`, or `Integer`, while the result we want to compute is an **int, long, or double**. Java 8 provides three specialized intermediate operations to convert from an object stream to a **primitive stream**:

- **`mapToInt(ToIntFunction<? super T>)`**: converts each `T` element into an **`int`**, producing an **`IntStream`**.
- **`mapToLong(ToLongFunction<? super T>)`**: converts each `T` element into a **`long`**, producing a **`LongStream`**.
- **`mapToDouble(ToDoubleFunction<? super T>)`**: converts each `T` element into a **`double`**, producing a **`DoubleStream`**.

These APIs still apply in modern Java versions. All three solve the problem of **mapping each input element to a single primitive numeric value** (one-to-one mapping), while unlocking terminal operations such as **`sum()`**, **`average()`**, **`summaryStatistics()`**, **`min()`**, and **`max()`** that standard `Stream<T>` does not provide directly.

This lesson explains the API signatures, relationship to functional interfaces, laziness, type inference, boxing/unboxing, null and invalid string handling, arithmetic overflow, `double` precision, empty stream results, and converting back and forth between object streams and primitive streams. Standalone examples are written in Java 8 syntax with `javac`/`java` commands and stdout. Notes on modern JDKs use only still-valid knowledge.

## 2. Position of the Three Methods in a Stream Pipeline

A pipeline has three easily identifiable parts:

~~~text
Source: List<Product> or Stream<String>
                  |
                  v
          Stream<T> (object stream)
                  |
       mapToInt / mapToLong / mapToDouble
                  |
          +-------+--------+
          |       |        |
          v       v        v
      IntStream LongStream DoubleStream
          |       |        |
          +-------+--------+
                  |
     filter, map, sum, average, max,
     min, summaryStatistics, toArray...
                  |
                  v
            Final Result
~~~

Example converting numeric strings to `int`:

~~~java
int total = java.util.stream.Stream.of("10", "20", "5")
    .mapToInt(Integer::parseInt)
    .sum();
~~~

**total = 35**. Here:

1. **`Stream.of(...)`** creates a `Stream<String>`.
2. **`Integer::parseInt`** is a function taking `String` and returning **`int`**.
3. **`mapToInt(...)`** creates an `IntStream`, not a `Stream<Integer>`.
4. **`sum()`** is the terminal operation of `IntStream`.

`mapToInt` does not compute the sum itself; **`sum()`** is what consumes the pipeline. Mapping is typically lazy: if you only declare an `IntStream` without calling a terminal operation, `parseInt` is not necessarily executed yet.

### Reminder of the Single-Use Rule

**`Stream`, `IntStream`, `LongStream`, and `DoubleStream` can each be operated on only once.** After calling `sum()` or `count()`, do not call another terminal operation on that same stream object.

Wrong:

~~~java
java.util.stream.IntStream ages =
    java.util.stream.Stream.of("18", "24")
        .mapToInt(Integer::parseInt);

int total = ages.sum();
long count = ages.count(); // Wrong: reusing IntStream.
~~~

The right approach is to create a fresh Stream from the source or compute multiple statistics in one pass:

~~~java
java.util.IntSummaryStatistics stats =
    java.util.stream.Stream.of("18", "24")
        .mapToInt(Integer::parseInt)
        .summaryStatistics();
~~~

The snippets above illustrate the API and are not standalone programs. **`stats`** contains count, sum, min, max, and average from **a single terminal operation**.

## 3. Signatures and Functional Interfaces

On **`Stream<T>`**, the key signatures are:

~~~java
IntStream mapToInt(ToIntFunction<? super T> mapper);

LongStream mapToLong(ToLongFunction<? super T> mapper);

DoubleStream mapToDouble(ToDoubleFunction<? super T> mapper);
~~~

These are simplified signatures for explaining the API; the type names belong to **`java.util.stream`** and **`java.util.function`**.

Each functional interface has **one abstract method**:

~~~java
int applyAsInt(T value);

long applyAsLong(T value);

double applyAsDouble(T value);
~~~

Example mapping via lambda:

~~~java
List<String> numbers = Arrays.asList("4", "6", "9");

int sum = numbers.stream()
    .mapToInt(s -> Integer.parseInt(s))
    .sum();
~~~

You can also use a method reference for brevity:

~~~java
int sum = numbers.stream()
    .mapToInt(Integer::parseInt)
    .sum();
~~~

Both return **19**. These snippets require declaring `List` and importing `Arrays` inside a method.

### Why Does the Mapper Accept `T` Yet Return a Primitive?

**`ToIntFunction<T>`** takes an input object of type `T` and returns an **`int`**. This is not **`Function<T,Integer>`** returning an `Integer` object. The distinction reduces the need to box every numeric value in pipelines that only perform arithmetic.

| Mapper | Input Type | Return Type | Used With |
| --- | --- | --- | --- |
| **`Function<T,R>`** | `T` | `R` (reference type) | `map(...)` |
| **`ToIntFunction<T>`** | `T` | `int` | `mapToInt(...)` |
| **`ToLongFunction<T>`** | `T` | `long` | `mapToLong(...)` |
| **`ToDoubleFunction<T>`** | `T` | `double` | `mapToDouble(...)` |

**`? super T`** in the signature lets you pass a mapper handling `T` or a supertype of `T`, matching Java generics variance rules. Users rarely need to write the wildcard manually with lambdas or method references; `javac` target typing resolves it.

## 4. `mapToInt`: From Objects to `IntStream`

Use **`mapToInt`** when each object maps to an `int` value and you want to perform integer operations.

Common cases:

~~~java
List<String> words = Arrays.asList("Java", "API", "Stream");

int totalLength = words.stream()
    .mapToInt(String::length)
    .sum(); // 4 + 3 + 6 = 13
~~~

Or:

~~~java
List<Integer> values = Arrays.asList(2, 5, 8);

int sum = values.stream()
    .mapToInt(Integer::intValue)
    .sum(); // 15
~~~

With **`List<Integer>`**, **`Integer::intValue`** unboxes to `int`. With a list of `Product`, the mapper could be **`Product::getQuantity`**, if `getQuantity()` returns `int`.

### Useful Terminal Operations on `IntStream`

| Operation | Return Type | Meaning |
| --- | --- | --- |
| **`sum()`** | `int` | Sum of elements |
| **`average()`** | `OptionalDouble` | Average if elements exist |
| **`min() / max()`** | `OptionalInt` | Minimum/maximum value if present |
| **`count()`** | `long` | Number of elements |
| **`summaryStatistics()`** | `IntSummaryStatistics` | Count, sum, min, max, average |
| **`toArray()`** | `int[]` | Collects primitive ints |
| **`boxed()`** | `Stream<Integer>` | Converts back to an object stream |
| **`mapToObj(...)`** | `Stream<R>` | Turns each `int` into an object `R` |

Not every operation returns `int`. **`average()`** returns `OptionalDouble` because an average may be fractional and the stream may be empty; **`count()`** returns `long` to hold element counts exceeding `int` range.

## 5. `mapToLong`: Large Counts and Monetary Totals in Integer Units

Use **`mapToLong`** when the mapped value is `long`, especially for values that can exceed `int` range.

Example:

~~~java
List<Integer> amounts = Arrays.asList(1_000_000_000, 1_000_000_000);

long total = amounts.stream()
    .mapToLong(Integer::longValue)
    .sum(); // 2_000_000_000L
~~~

An application might use `long` to store **cents** instead of `double` for currency. For example, `Order` has **`getTotalCents()`** returning `long`:

~~~java
long totalCents = orders.stream()
    .mapToLong(Order::getTotalCents)
    .sum();
~~~

This is an illustrative snippet; `Order` and `orders` must be defined.

### Multiplying `int` With `long`: Watch Where Arithmetic Occurs

Consider the mapper:

~~~java
long amount = order.getQuantity() * order.getUnitCents();
~~~

If **`getQuantity()`** returns `int` and **`getUnitCents()`** returns `long`, multiplication uses `long` because Java applies binary numeric promotion. However, if both methods return **`int`**, the expression multiplies as `int` **before** assigning to `long`, which can overflow `int`.

Correct when both inputs are `int` and the result needs `long`:

~~~java
long amount = (long) order.getQuantity() * order.getUnitPrice();
~~~

Or:

~~~java
long amount = Math.multiplyExact(
    (long) order.getQuantity(),
    (long) order.getUnitPrice());
~~~

These snippets are illustrative and require matching methods on `Order`. Choosing wider `long` **does not automatically guarantee no overflow**: `long` also has limits, and **`LongStream.sum()`** does not check for overflow.

## 6. `mapToDouble`: Floating-Point Values and Averages

Use **`mapToDouble`** when each element maps to **`double`**, such as scores, temperatures, or measurements.

~~~java
List<Double> temperatures = Arrays.asList(21.5, 22.0, 23.5);

double average = temperatures.stream()
    .mapToDouble(Double::doubleValue)
    .average()
    .orElse(Double.NaN);
~~~

The average is **22.333...** (illustrative snippet). **`DoubleStream.average()`** returns **`OptionalDouble`** because an empty stream has no average.

If a `SensorReading` object has `getValue()` returning `double`:

~~~java
double maxReading = readings.stream()
    .mapToDouble(SensorReading::getValue)
    .max()
    .orElseThrow(IllegalStateException::new);
~~~

This illustrative snippet requires `readings` and `SensorReading` to be defined. **`orElseThrow(...)`** fits when the application contract requires at least one reading; **`orElse(...)`** makes sense only when a default value has clear business meaning.

### `double` Is Not Exact Decimal Arithmetic

**`double`** is an IEEE 754 binary floating-point type, so many decimal fractions like 0.1 cannot be represented exactly. `DoubleStream.sum()`/`average()` have specific contracts regarding arithmetic precision, summation order, and special values such as **`NaN`**.

Use **`mapToDouble`** for measurements or data with inherent floating-point semantics. For money requiring decimal exactness, usually prefer:

- **`long`** representing the smallest unit when the contract permits and the range is sufficient; or
- **`BigDecimal`** with explicitly defined scale/rounding rules.

Do not casually convert `BigDecimal` to `double` just to call **`DoubleStream.sum()`**.

---

## 7. Complete Program: Three Mappings on a `Product` Object

Create the file **`PrimitiveMappingDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.List;

public class PrimitiveMappingDemo {

    static final class Product {
        private final String name;
        private final int quantity;
        private final long unitCents;
        private final double rating;

        Product(String name, int quantity, long unitCents,
                double rating) {
            this.name = name;
            this.quantity = quantity;
            this.unitCents = unitCents;
            this.rating = rating;
        }

        int getQuantity() {
            return quantity;
        }

        long getUnitCents() {
            return unitCents;
        }

        double getRating() {
            return rating;
        }
    }

    public static void main(String[] args) {
        List<Product> products = Arrays.asList(
            new Product("Pen", 2, 125L, 4.0),
            new Product("Book", 3, 425L, 5.0));

        int totalQuantity = products.stream()
            .mapToInt(Product::getQuantity)
            .sum();

        long totalCents = products.stream()
            .mapToLong(p -> p.getQuantity() * p.getUnitCents())
            .sum();

        double averageRating = products.stream()
            .mapToDouble(Product::getRating)
            .average()
            .orElse(Double.NaN);

        System.out.println("Total quantity: " + totalQuantity);
        System.out.println("Total cents: " + totalCents);
        System.out.println("Average rating: " + averageRating);

        int[] quantities = products.stream()
            .mapToInt(Product::getQuantity)
            .toArray();

        System.out.println(
            "Quantities: " + Arrays.toString(quantities));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 PrimitiveMappingDemo.java
java PrimitiveMappingDemo
~~~

Output:

~~~text
Total quantity: 5
Total cents: 1525
Average rating: 4.5
Quantities: [2, 3]
~~~

**Explanation of each pipeline:**

1. **`products.stream()`** creates a `Stream<Product>` from the List.
2. **`mapToInt(Product::getQuantity)`** yields 2 and 3; sum is 5.
3. **`mapToLong(...)`** produces `long` values by multiplying quantity by `unitCents`: 2×125 + 3×425 = 1525 cents.
4. **`mapToDouble(Product::getRating)`** produces 4.0 and 5.0; average is 4.5.
5. **`toArray()`** on `IntStream` returns **`int[]`**, not `Integer[]`.
6. Each call to **`products.stream()`** creates a new Stream. No pipeline is consumed twice.

**Note:** the field `name` is included to model `Product`, though not every field needs to be mapped. Pick the right property for the primitive mapper and avoid mixing quantities with monetary amounts.

## 8. `map(...)` and `mapToInt(...)` Differ in Output Type

A pipeline using **`map(String::length)`**:

~~~java
Stream<Integer> boxedLengths = words.stream()
    .map(String::length);
~~~

creates **`Stream<Integer>`**. Each `int` returned by `String.length()` is boxed into an `Integer` to fit the generic `Stream<R>`.

Whereas:

~~~java
IntStream primitiveLengths = words.stream()
    .mapToInt(String::length);
~~~

creates **`IntStream`**, a stream of primitive `int`s. This can reduce boxing when performing only arithmetic operations.

| Criterion | `map(String::length)` | `mapToInt(String::length)` |
| --- | --- | --- |
| Return type | `Stream<Integer>` | `IntStream` |
| Element value | `Integer` object | `int` |
| Has **`sum()`** directly? | No | Yes |
| Has **`summaryStatistics()`** directly? | Not via the same API | Yes |
| Has **`collect(Collectors.toList())`** directly? | Yes | No; needs `boxed`/`mapToObj` |
| Appropriate when | Object/generic pipeline needed | Primitive numeric calculations |

It is not that **`map`** is wrong or obsolete; it is the general object transformation. When the output is numeric and aggregations are needed, **`mapToInt/Long/Double`** is usually clearer.

### When You Need to Return to Objects

On `IntStream`:

~~~java
Stream<Integer> integers = lengths.boxed();
~~~

Or:

~~~java
Stream<String> labels = lengths.mapToObj(n -> "length=" + n);
~~~

These snippets are illustrative; each call requires an **unconsumed** `IntStream`. Do not invoke both on the same `lengths` if the first operation already linked or consumed it in a pipeline.

**`boxed()`** converts a primitive stream into an object stream of its corresponding wrapper:

- `IntStream.boxed()` → `Stream<Integer>`.
- `LongStream.boxed()` → `Stream<Long>`.
- `DoubleStream.boxed()` → `Stream<Double>`.

If you want Strings instead of numeric wrappers, **`mapToObj(...)`** is better than `boxed()` followed by `map(...)`.

## 9. Complete Example: Primitive Arithmetic and Back to Object Stream

Create the file **`MappingAndBoxingDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

public class MappingAndBoxingDemo {

    public static void main(String[] args) {
        List<String> words =
            Arrays.asList("Java", "API", "Stream");

        List<Integer> boxedByMap = words.stream()
            .map(String::length)
            .collect(Collectors.toList());

        int totalLength = words.stream()
            .mapToInt(String::length)
            .sum();

        IntSummaryStatistics stats = words.stream()
            .mapToInt(String::length)
            .summaryStatistics();

        List<Integer> boxedAgain = words.stream()
            .mapToInt(String::length)
            .boxed()
            .collect(Collectors.toList());

        List<String> labels = words.stream()
            .mapToInt(String::length)
            .mapToObj(n -> "#" + n)
            .collect(Collectors.toList());

        System.out.println("map: " + boxedByMap);
        System.out.println("sum: " + totalLength);
        System.out.println("boxed: " + boxedAgain);
        System.out.println("labels: " + labels);
        System.out.println("min/max: " +
            stats.getMin() + "/" + stats.getMax());
        System.out.println("average: " +
            String.format(Locale.ROOT, "%.2f",
                stats.getAverage()));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 MappingAndBoxingDemo.java
java MappingAndBoxingDemo
~~~

Stdout:

~~~text
map: [4, 3, 6]
sum: 13
boxed: [4, 3, 6]
labels: [#4, #3, #6]
min/max: 3/6
average: 4.33
~~~

**Analysis:**

- **`map(String::length)`** produces `Stream<Integer>`; the collector builds `[4, 3, 6]`.
- **`mapToInt(String::length)`** produces `IntStream`; `sum` directly yields 13.
- **`summaryStatistics()`** runs another pass and supplies min=3, max=6, average=13/3.
- **`boxed()`** brings the `int` values back to `Stream<Integer>`.
- **`mapToObj(...)`** produces a `Stream<String>` of labels.
- **`Locale.ROOT`** ensures formatting uses a dot decimal point as in the stdout above, independent of the machine's default locale.

Some people overuse chains like **`map(...).mapToInt(Integer::intValue)`** when only `String.length()` is needed. If the goal is arithmetic, calling **`mapToInt(String::length)`** directly is usually better to avoid an intermediate boxing/unboxing round trip.

---

## 10. Using Properly Typed Mappers: `ToIntFunction`, `ToLongFunction`, `ToDoubleFunction`

These functional interfaces can be used via lambdas, method references, or reusable function objects.

~~~java
ToIntFunction<String> length = String::length;

int total = words.stream()
    .mapToInt(length)
    .sum();
~~~

This illustrative snippet requires importing `java.util.function.ToIntFunction` and defining `words`. **`ToIntFunction<T>`** takes a `T` and returns `int`.

Similarly:

~~~java
ToLongFunction<String> parsedLong = Long::parseLong;

long total = numericTexts.stream()
    .mapToLong(parsedLong)
    .sum();
~~~

And:

~~~java
ToDoubleFunction<String> parsedDouble =
    Double::parseDouble;

double total = decimalTexts.stream()
    .mapToDouble(parsedDouble)
    .sum();
~~~

These examples require importing `ToLongFunction`, `ToDoubleFunction`, and declaring appropriate source collections.

### Overloads and Method References

**`Integer::parseInt`** has overloads taking `(String)` and `(String, int radix)`. In a **`ToIntFunction<String>`** context, the compiler selects the single-`String`-parameter method.

If a lambda needs a condition, radix, or fallback, write it explicitly:

~~~java
int result = Stream.of("FF", "10")
    .mapToInt(s -> Integer.parseInt(s, 16))
    .sum(); // 255 + 16 = 271
~~~

When a converter can throw an exception, a method reference does not automatically convert errors into `Optional`. For instance, **`Integer.parseInt("oops")`** still throws `NumberFormatException` when the mapper runs.

### Generic Target Typing

If the source is **`Stream<? extends Number>`**, a mapper can accept `Number` and return a primitive:

~~~java
ToDoubleFunction<Number> asDouble =
    Number::doubleValue;
~~~

It can then be used on `Stream<Number>` or `Stream<? extends Number>` under target-typing rules. **`? super T`** in `mapToDouble`'s signature enables mappers that accept a broader input type.

Avoid raw types when unnecessary; explicit generic declarations let `javac` catch wrong mappings before runtime.

## 11. Should `filter` Be Placed Before or After `mapToInt`?

Functionally, there are two kinds of filtering:

- **Filtering objects** by properties of `T` before conversion.
- **Filtering numeric values** after conversion.

Illustrative example:

~~~java
long count = users.stream()
    .filter(User::isActive)
    .mapToInt(User::getAge)
    .filter(age -> age >= 18)
    .count();
~~~

This is an illustrative snippet requiring `User` and `users` to be defined. The first `filter` takes `Predicate<User>`; the second `filter` takes `IntPredicate`.

**When to filter before:** if the condition discards data that would be expensive for the mapper to process, filtering first avoids unnecessary conversion. For instance, if empty Strings should be dropped before `parseInt`, filter first.

**When to filter after:** if the condition relies directly on the converted numeric value, use a primitive filter to express the requirement clearly.

Never reorder stages arbitrarily when the mapper can throw errors. For instance, **`parseInt`** fails on invalid strings; if certain values may be skipped by policy, handle them before the mapper or use a parser returning a controllable result.

### `mapToInt` Differs From `flatMapToInt`

**`mapToInt`** maps **each `T` element to one `int`**. If each object contains **multiple numbers** that need flattening, use **`flatMapToInt`**.

Illustrative example:

~~~java
int total = groups.stream()
    .flatMapToInt(group -> group.getNumbers()
        .stream()
        .mapToInt(Integer::intValue))
    .sum();
~~~

If `group.getNumbers()` is `List<Integer>`, each group can contribute multiple numbers, unlike `mapToInt` which returns only one `int` per group.

Do not try to make **`mapToInt`** return **`int[]`** or **`IntStream`** from the mapper: the signature requires an **`int`** return value, not a sub-stream or array.

---

## 12. Handling Null and Invalid Input Strings

When calling:

~~~java
Stream.of("12", null, "8")
    .mapToInt(Integer::parseInt)
    .sum();
~~~

the mapper encounters `null` and can throw an error. **`mapToInt`** does not automatically drop nulls or fix invalid strings.

A workflow suitable when nulls and blank strings are allowed to be **skipped**:

~~~java
int total = texts.stream()
    .filter(Objects::nonNull)
    .map(String::trim)
    .filter(s -> !s.isEmpty())
    .mapToInt(Integer::parseInt)
    .sum();
~~~

This illustrative snippet requires `java.util.Objects` and an appropriate `texts`.

**However, skipping is not always right.** In critical systems, null or invalid data may need to be **rejected** with a clear error message. Policy should be defined before writing the pipeline.

Watch these cases:

- **`" 12 "`**: `parseInt(String)` does not strip spaces automatically; `trim()` helps if policy permits.
- **`""`**: `parseInt` throws `NumberFormatException`; skipping or failing depends on the contract.
- **`"12x"`**: `trim` does not turn it into a number; still invalid.
- **value outside `int` range**: `Integer.parseInt` throws `NumberFormatException`.
- **`null Integer`** with `Integer::intValue`: unboxing fails with `NullPointerException`.
- **`Double.parseDouble`** accepts special representations like `NaN`/`Infinity` per API; check explicitly if business rules only allow finite numbers.

### Complete Example: Conditional Input Data Pipeline

Create the file **`NumericInputPipelineDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.stream.Stream;

public class NumericInputPipelineDemo {

    public static void main(String[] args) {
        List<String> raw = Arrays.asList(
            "10", null, " 20 ", "", "5");

        int sum = raw.stream()
            .filter(Objects::nonNull)
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .mapToInt(Integer::parseInt)
            .sum();

        OptionalDouble average = raw.stream()
            .filter(Objects::nonNull)
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .mapToDouble(Double::parseDouble)
            .average();

        OptionalInt emptyMax = Stream.<String>empty()
            .mapToInt(Integer::parseInt)
            .max();

        int emptySum = Stream.<String>empty()
            .mapToInt(Integer::parseInt)
            .sum();

        System.out.println("Sum: " + sum);
        System.out.println("Average: " +
            String.format(Locale.ROOT, "%.2f",
                average.orElse(0.0)));
        System.out.println("Empty max present: " +
            emptyMax.isPresent());
        System.out.println("Empty sum: " + emptySum);

        try {
            Stream.of("10", "oops")
                .mapToInt(Integer::parseInt)
                .sum();
        } catch (NumberFormatException ex) {
            System.out.println(
                "Invalid input: NumberFormatException");
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 NumericInputPipelineDemo.java
java NumericInputPipelineDemo
~~~

Output:

~~~text
Sum: 35
Average: 11.67
Empty max present: false
Empty sum: 0
Invalid input: NumberFormatException
~~~

**Explanation:**

1. The pipeline drops null, trims whitespace, drops empty strings, and then parses `"10"`, `"20"`, `"5"`.
2. Sum is 35; average is 35/3, formatted as 11.67.
3. **`max()`** on an empty `IntStream` returns an empty `OptionalInt`.
4. **`sum()`** on an empty `IntStream` returns **`0`**. This does not prove the source actually contained the value 0.
5. **`Integer.parseInt("oops")`** throws `NumberFormatException` when the terminal reaches that element; **`mapToInt`** does not handle parse errors on its own.

If invalid data must be reported per row, a pipeline transforming strings into objects holding results and errors may be better than dropping them via `filter`. Do not swallow exceptions carelessly just to get a sum.

## 13. Empty Streams and `OptionalInt`, `OptionalLong`, `OptionalDouble`

Some terminal operations return primitives directly, while others return specialized **`Optional`** types:

| Operation | `IntStream` | `LongStream` | `DoubleStream` |
| --- | --- | --- | --- |
| **`sum()`** | `int`, empty → 0 | `long`, empty → 0L | `double`, empty → 0.0 |
| **`count()`** | `long` | `long` | `long` |
| **`average()`** | `OptionalDouble` | `OptionalDouble` | `OptionalDouble` |
| **`min()`** | `OptionalInt` | `OptionalLong` | `OptionalDouble` |
| **`max()`** | `OptionalInt` | `OptionalLong` | `OptionalDouble` |
| **`findFirst()`** | `OptionalInt` | `OptionalLong` | `OptionalDouble` |
| **`summaryStatistics()`** | `IntSummaryStatistics` | `LongSummaryStatistics` | `DoubleSummaryStatistics` |

Point to remember: an **empty `OptionalDouble`** does not mean an average of 0. If you call **`orElse(0.0)`**, that is an **application fallback policy**, not the mathematical definition of the average of an empty set.

Example:

~~~java
OptionalDouble avg = Stream.<String>empty()
    .mapToInt(String::length)
    .average();

System.out.println(avg.isPresent()); // false
~~~

This illustrative snippet requires importing `OptionalDouble` and `Stream`.

If the application requires at least one element, you can use **`orElseThrow(...)`** with an appropriate exception. In analytics systems, it is often better to keep **`OptionalDouble`** so the caller decides how to handle missing data.

### Streams Containing Null When Counting

For example, **`Stream.of((String) null).mapToInt(...)`** has one null element, and the mapper can fail when executed. **`Stream.empty()`** has **zero elements**. Do not confuse a stream containing null with an empty stream.

---

## 14. Overflow: Widening to `long` at the Right Time

**`IntStream.sum()`** uses Java `int` arithmetic. If the sum exceeds **`Integer.MIN_VALUE .. Integer.MAX_VALUE`**, the result can **overflow** without throwing an exception automatically.

Example:

~~~java
List<Integer> values =
    Arrays.asList(Integer.MAX_VALUE, 1);

int wrapped = values.stream()
    .mapToInt(Integer::intValue)
    .sum();
~~~

The value of **`wrapped`** is **`Integer.MIN_VALUE`** (-2147483648). If the goal is the mathematical sum 2147483648, widen the type before summing:

~~~java
long exact = values.stream()
    .mapToLong(Integer::longValue)
    .sum();
~~~

**`exact`** equals 2147483648L.

### Converting Types After `sum` Is Too Late

Wrong:

~~~java
long stillWrong = (long) values.stream()
    .mapToInt(Integer::intValue)
    .sum();
~~~

The sum already overflowed inside `int` first, and only afterward was cast to `long`; the corrupted value cannot be recovered.

Correct:

~~~java
long total = values.stream()
    .mapToLong(Integer::longValue)
    .sum();
~~~

If the `long` values themselves can sum beyond `long` limits, `LongStream.sum()` also risks overflow. When checking is needed:

~~~java
long checked = values.stream()
    .mapToLong(Integer::longValue)
    .reduce(0L, Math::addExact);
~~~

This is an illustrative snippet with `values` of type `List<Integer>`; **`Math.addExact(long,long)`** throws `ArithmeticException` if the sum overflows `long`. However, in a **parallel stream**, reduction must respect associativity contracts and exception handling of the operation; prefer simple, sequential execution and thorough testing when financial or arithmetic exactness is required.

### Multiplying Before Mapping

If you need `quantity × unitPrice` where both are `int`, use **`(long) quantity * unitPrice`** before returning from `mapToLong`. Changing only the mapper's return type after an `int` multiplication has already overflowed will not fix the bug.

## 15. `BigDecimal` for Money and Limits of `double`

**`DoubleStream.sum()`** is very useful for measurements, yet does not guarantee decimal exactness for values like 0.10 and 0.20. For money, consider **`BigDecimal`**.

Example:

~~~java
BigDecimal total = money.stream()
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

This illustrative snippet requires importing `BigDecimal` and having a `money` list. **`BigDecimal("0.10")`** and **`BigDecimal("0.20")`** add up accurately to **`0.30`** in decimal arithmetic.

Notes:

- Prefer constructing `BigDecimal` from **decimal strings** or appropriate factories when exact decimal values are required; avoid carelessly calling **`new BigDecimal(0.1)`**.
- `BigDecimal` has no primitive stream; it is processed in **`Stream<BigDecimal>`** with `reduce` or a suitable collector.
- If the business domain uses `long` in cents, **`mapToLong`** can also work very well when multiplications and additions are designed to avoid overflow.
- Do not convert `BigDecimal` to `double` and claim monetary sums are always exact.

### Complete Example: Overflow and Money

Create the file **`NumericOverflowDemo.java`**:

~~~java
import java.math.BigDecimal;
import java.util.Arrays;
import java.util.List;

public class NumericOverflowDemo {

    public static void main(String[] args) {
        List<Integer> values =
            Arrays.asList(Integer.MAX_VALUE, 1);

        int wrapped = values.stream()
            .mapToInt(Integer::intValue)
            .sum();

        long widened = values.stream()
            .mapToLong(Integer::longValue)
            .sum();

        System.out.println("Int sum: " + wrapped);
        System.out.println("Long sum: " + widened);

        try {
            Math.toIntExact(widened);
        } catch (ArithmeticException ex) {
            System.out.println(
                "Narrowing: ArithmeticException");
        }

        List<BigDecimal> prices = Arrays.asList(
            new BigDecimal("0.10"),
            new BigDecimal("0.20"));

        BigDecimal exactMoney = prices.stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println("Exact money: " + exactMoney);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 NumericOverflowDemo.java
java NumericOverflowDemo
~~~

Stdout:

~~~text
Int sum: -2147483648
Long sum: 2147483648
Narrowing: ArithmeticException
Exact money: 0.30
~~~

**Analysis:** `int` sum overflowed; `mapToLong` sums in `long`; `Math.toIntExact` permits narrowing only if the value fits in `int`. `BigDecimal` performs exact decimal addition on the two string inputs.

**Do not overgeneralize:** `mapToLong` does not solve every overflow or precision problem. It simply provides an integer type with a wider range than `int`.

---

## 16. Converting Between Primitive Streams

Once you have an `IntStream`, `LongStream`, or `DoubleStream`, you can continue transforming with specialized operations.

Familiar APIs:

- **`IntStream.map(IntUnaryOperator)`**: `int` → `int`.
- **`IntStream.mapToLong(IntToLongFunction)`**: `int` → `long`.
- **`IntStream.mapToDouble(IntToDoubleFunction)`**: `int` → `double`.
- **`IntStream.mapToObj(IntFunction<R>)`**: `int` → `R`.
- **`IntStream.asLongStream()`** and **`asDoubleStream()`**: widen values to another primitive stream type.
- **`LongStream.mapToInt(LongToIntFunction)`** or **`mapToDouble(LongToDoubleFunction)`**.
- **`DoubleStream.mapToInt(DoubleToIntFunction)`** or **`mapToLong(DoubleToLongFunction)`**.
- **`boxed()`**: convert a primitive stream into a wrapper Stream.

Example:

~~~java
long total = Stream.of("2", "5", "8")
    .mapToInt(Integer::parseInt)
    .asLongStream()
    .sum();
~~~

**`total = 15L`**. No boxing is required just to convert `IntStream` to `LongStream`.

### Converting From `double` to `int` Can Lose Data

**`DoubleStream.mapToInt(d -> (int) d)`** performs a Java **narrowing conversion**: the fractional part is truncated toward zero, and out-of-range/`NaN` values follow special conversion rules. This is not round-to-nearest.

If specific rounding is needed, use **`Math.round(...)`** and verify the result type and range:

~~~java
long rounded = Math.round(3.6); // 4L
~~~

Do not confuse rounding with narrowing casts if data is precision-sensitive.

### `mapToObj` vs. `boxed`

- **`boxed()`** preserves the numeric value inside a wrapper: `3` → `Integer(3)`.
- **`mapToObj(...)`** lets you construct any object `R`: `3` → `"3 items"`, a DTO, a `record` (on modern JDKs), or a domain object.

In a Java 8 lesson, runnable examples use regular classes rather than records to maintain JDK 8 compilability.

## 17. Complete Example: Chaining Numeric Transformations

Create the file **`PrimitiveConversionDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

public class PrimitiveConversionDemo {

    public static void main(String[] args) {
        List<String> texts = Arrays.asList("2", "5", "8");

        long sumAsLong = texts.stream()
            .mapToInt(Integer::parseInt)
            .asLongStream()
            .sum();

        double averageAsDouble = texts.stream()
            .mapToLong(Long::parseLong)
            .asDoubleStream()
            .average()
            .orElse(Double.NaN);

        List<Integer> squares = texts.stream()
            .mapToInt(Integer::parseInt)
            .map(n -> n * n)
            .boxed()
            .collect(Collectors.toList());

        List<String> formatted = texts.stream()
            .mapToDouble(Double::parseDouble)
            .mapToObj(n ->
                String.format(Locale.ROOT, "%.1f", n))
            .collect(Collectors.toList());

        System.out.println("Long sum: " + sumAsLong);
        System.out.println("Double average: " +
            averageAsDouble);
        System.out.println("Squares: " + squares);
        System.out.println("Formatted: " + formatted);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 PrimitiveConversionDemo.java
java PrimitiveConversionDemo
~~~

Stdout:

~~~text
Long sum: 15
Double average: 5.0
Squares: [4, 25, 64]
Formatted: [2.0, 5.0, 8.0]
~~~

**Explanation:**

1. **`mapToInt(Integer::parseInt)`** converts Strings to `int`; **`asLongStream()`** widens to `long` and then sums.
2. **`mapToLong(Long::parseLong)`** reads Strings as `long`; **`asDoubleStream()`** produces `double` primitive values, averaging 5.0.
3. **`map(n -> n * n)`** on `IntStream` is **`IntStream.map`**, still returning `IntStream`; after **`boxed()`**, `collect` produces `List<Integer>`.
4. **`mapToDouble(Double::parseDouble)`** produces a `DoubleStream`; **`mapToObj`** formats each number as a String using `Locale.ROOT`.
5. All pipelines are created fresh from **`texts.stream()`**, without reusing a Stream after a terminal operation.

## 18. Revisiting `Stream.map` vs. `mapTo*` Methods on Primitive Streams

This is an important distinction when reading code:

~~~java
Stream<String> source = Stream.of("10", "20");
IntStream ints = source.mapToInt(Integer::parseInt);
~~~

After the second line, the object held in `ints` is an **`IntStream`**. If you want to convert **`int` to `long`**, you do not call **`ints.mapToLong(Integer::longValue)`** because the input type is now primitive `int`, not an `Integer` object. On `IntStream`, the corresponding mapper accepts **`int`**.

Use:

~~~java
LongStream widened = ints.mapToLong(i -> (long) i);
~~~

Or simply:

~~~java
LongStream widened = ints.asLongStream();
~~~

These are alternative illustrative snippets: **do not reuse the same `ints` for both branches**. Calling an intermediate operation links a Stream into a pipeline; splitting two branches off the same Stream is not a valid model.

### API Selection Table by Current Stream Type

| Current Source Type | Desired Result | Choose |
| --- | --- | --- |
| `Stream<T>` | `Stream<R>` | `map(Function<T,R>)` |
| `Stream<T>` | `IntStream` | `mapToInt(ToIntFunction<T>)` |
| `Stream<T>` | `LongStream` | `mapToLong(ToLongFunction<T>)` |
| `Stream<T>` | `DoubleStream` | `mapToDouble(ToDoubleFunction<T>)` |
| `IntStream` | `IntStream` | `map(IntUnaryOperator)` |
| `IntStream` | `LongStream` | `mapToLong(IntToLongFunction)` / `asLongStream()` |
| `IntStream` | `DoubleStream` | `mapToDouble(IntToDoubleFunction)` / `asDoubleStream()` |
| `IntStream` | `Stream<R>` | `mapToObj(IntFunction<R>)` |
| `LongStream` | `Stream<Long>` | `boxed()` |
| `DoubleStream` | `Stream<Double>` | `boxed()` |

This is why a method reference must have a **signature compatible with the functional interface of the pipeline stage being called**. Changing from `Stream<Integer>` to `IntStream` switches the mapper's input type from `Integer` object to primitive `int`.

---

## 19. Performance: Benefits of Primitive Streams and Their Limits

Primitive streams help avoid unnecessary **boxing/unboxing** in numeric processing steps, especially across many elements.

Example:

~~~java
int sum = values.stream()
    .mapToInt(Integer::intValue)
    .sum();
~~~

compared with a general boxed pipeline:

~~~java
int sum = values.stream()
    .reduce(0, Integer::sum);
~~~

These two snippets are alternatives assuming `values` is a `List<Integer>` without nulls. The first clearly states intent to switch to primitives and sum. The second is still valid yet uses the generic `reduce` API and may incur boxing/unboxing operations.

**Do not claim `mapToInt` is always faster in every situation.** Performance depends on data source, JIT, element count, mapper complexity, collection strategy, parallelism, and memory layout. Measure with real benchmarks when optimization matters.

Other factors:

- If the input is already `List<Integer>`, those `Integer` objects already exist; `mapToInt` only avoids boxing in **subsequent arithmetic steps**, without magically making input data primitive.
- If the data is already in an **`int[]`**, **`Arrays.stream(intArray)`** returns `IntStream` directly, which can be simpler than creating a `Stream<Integer>`.
- **`IntStream.range(...)`** provides an integer sequence over a range; no need to allocate a list of `Integer` just to run a numeric loop.
- For very small datasets, readable code and contract correctness usually matter more than micro-level boxing costs.

### Parallelism Does Not Automatically Eliminate Overhead

You can use **`parallelStream().mapToInt(...).sum()`**, though it is not automatically faster than sequential. The mapper must avoid mutable shared state and side effects; work splitting, combining costs, and source size determine effectiveness.

With floating-point numbers, changing summation order in parallel execution can alter `double` results due to the non-associativity of floating-point arithmetic. Do not use parallelism as a way to guarantee more accurate `double` results.

## 20. Laziness and Mapper Side Effects

An intermediate operation like **`mapToInt`** is usually **lazy**:

~~~java
IntStream lengths = words.stream()
    .mapToInt(word -> {
        System.out.println("Mapping: " + word);
        return word.length();
    });
~~~

Without a terminal operation, the mapper may not be called yet. When `sum()`/`toArray()`/`forEach(...)` is called, the pipeline is consumed.

However, do not use side effects inside a mapper as a mandatory part of business logic. Some terminal operations can optimize using source size and skip running the mapper if values do not need to be evaluated to produce the result; short-circuiting operations can also leave some elements unprocessed.

**Example to avoid:** using `mapToInt` solely to log each element, then calling `count()` expecting every log line to appear. A pipeline can optimize output count without running the mapper in valid contexts.

Prefer **pure mappers**: same input yields same output, no shared state mutations, no dependence on execution order. If side effects are genuinely needed, pick a terminal operation matching the requirement and understand its ordering rules.

## 21. Arithmetic Contracts of `double`: `NaN`, Infinity, and Precision

In `DoubleStream`, values may include **`NaN`**, **positive Infinity**, and **negative Infinity**. Terminal operations like `sum()`, `min()`, `max()`, and `average()` follow Java's floating-point arithmetic contracts, which do not always match ordinary real-number math.

### `NaN`

If a mapper returns **`Double.NaN`**, related summary results can become `NaN` per the API contract. If the application forbids `NaN`, filter or reject it explicitly:

~~~java
double total = readings.stream()
    .mapToDouble(SensorReading::getValue)
    .filter(Double::isFinite)
    .sum();
~~~

This is an illustrative snippet, and **`Double.isFinite(double)`** has existed since Java 8. Filtering out `NaN`/`Infinity` is a **data policy**, not automatically appropriate for every system. If anomalous values must raise an error instead of being skipped, validate beforehand.

### Floating-Point Summation

Because of binary rounding, **`DoubleStream.sum()`** can differ from an exact decimal sum. Do not compare `double` values using **`==`** when approximate comparison with a meaningful tolerance is needed. For currency, use `BigDecimal` or integer minor units as explained earlier.

### Difference Between "No Data" and `NaN`

- **`average()`** on an empty stream returns **`OptionalDouble.empty()`**.
- **`average()`** on a stream containing `NaN` can return an **`OptionalDouble` holding `NaN`**.

The two situations are not synonymous. **`isPresent()`** is not a check for finite data; check **`Double.isFinite(...)`** if the contract requires it.

---

## 22. Comparison Table of the Three Mapping Operations

| Aspect | `mapToInt` | `mapToLong` | `mapToDouble` |
| --- | --- | --- | --- |
| Input | `Stream<T>` | `Stream<T>` | `Stream<T>` |
| Mapper | `ToIntFunction<T>` | `ToLongFunction<T>` | `ToDoubleFunction<T>` |
| Mapper returns | `int` | `long` | `double` |
| Result | `IntStream` | `LongStream` | `DoubleStream` |
| `sum()` returns | `int` | `long` | `double` |
| `average()` returns | `OptionalDouble` | `OptionalDouble` | `OptionalDouble` |
| `min`/`max` returns | `OptionalInt` | `OptionalLong` | `OptionalDouble` |
| `toArray()` returns | `int[]` | `long[]` | `double[]` |
| `boxed()` returns | `Stream<Integer>` | `Stream<Long>` | `Stream<Double>` |
| Example applications | Length, quantity, age | Numeric ID, large count, cents | Temperature, score, measurement |
| Specific risks | `int` overflow | `long` overflow | Precision, `NaN`, `Infinity` |
| Reusable after terminal? | No | No | No |

**Type selection is not just "which type is larger."** Choose based on value domain, measurement style, accuracy requirements, and business contracts.

## 23. Common Mistakes

| Mistake | Why It Happens | How to Handle |
| --- | --- | --- |
| Using **`map(String::length)`** then calling `sum()` | `map` returns `Stream<Integer>`, which lacks `sum()` directly | Use `mapToInt` |
| Using `mapToInt` when mapper returns `String` | `ToIntFunction` must return `int` | Convert/parse to `int` |
| Using **`mapToInt(Integer::parseInt)`** with null | Mapper can encounter null | Validate/filter per policy |
| Calling `parseInt` on malformed strings | `NumberFormatException` | Clean/validate input, report errors clearly |
| Expecting `mapToInt` to run immediately | Intermediates are usually lazy | Needs a terminal operation |
| Calling two terminal operations on the same `IntStream` | Streams are single-use | Create a fresh Stream or `summaryStatistics` |
| Summing large values with `IntStream.sum()` | `int` overflow | Widen to `long` **before** summing |
| Summing `long` beyond range | `LongStream.sum()` can also overflow | Check range/`Math.addExact`/`BigInteger` |
| Calling **`average().getAsDouble()`** on an empty stream | Empty `OptionalDouble` | Check `isPresent` or use an intentional fallback |
| Using `orElse(0)` and treating empty average as real 0 | "No data" differs from value 0 | Keep `Optional` when needed |
| Using `double` for exact decimal currency | Floating-point rounding | `BigDecimal` or `long` minor units |
| Using **`Double::isFinite`** to silently drop all bad data | Can hide data issues | Explicitly choose reject vs. filter |
| Using **`(int) doubleValue`** thinking it equals `Math.round` | Cast truncates decimals with boundary rules | Use an appropriate rounding API |
| Calling `boxed()` and forgetting boxing cost | Converts primitive back to objects | Only call `boxed` when a wrapper Stream is needed |
| Using `mapToInt` to return multiple numbers per item | `mapToInt` is one-to-one | Use `flatMapToInt` if flattening is needed |
| Using parallel while mapper mutates shared List | Data races, side effects | Use pure mappers / suitable collectors |
| Using `count()` to ensure mapper side effects run | Optimizer may skip mapper | Never rely on side effects as invariants |
| Assigning `toArray` result to `Integer[]` | `IntStream.toArray` returns `int[]` | Use `int[]` or `boxed` |
| Narrowing `long` to `int` in mapper without checks | Possible silent data loss | Use `Math.toIntExact` when needed |
| Assuming `mapToDouble` always produces exact numbers | `double` is still floating-point | Define tolerance/`BigDecimal` |

## 24. Practice Exercises With Answers

### Exercise 1 — Converting String Lengths

Given `List<String> words = Arrays.asList("A","BB","CCC")`. Use one pipeline to compute total length.

**Answer:**

~~~java
int total = words.stream()
    .mapToInt(String::length)
    .sum();
~~~

**`total = 6`**. Requires importing `List`/`Arrays` and placing inside a method.

### Exercise 2 — Why Doesn't `map` Have `sum`?

What is the return type of **`Stream<String>.map(String::length)`**?

**Answer:** `Stream<Integer>`. Use **`mapToInt(String::length)`** to obtain an `IntStream` and call `sum()` directly.

### Exercise 3 — Summing Cents

`Order` has **`long getTotalCents()`**. Compute the total:

~~~java
long total = orders.stream()
    .mapToLong(Order::getTotalCents)
    .sum();
~~~

**Answer:** this is the right direction provided cent values fit in `long` and summing does not overflow. If data risks exceeding `long`, use safer arithmetic mechanisms.

### Exercise 4 — Average With No Elements

What happens with:

~~~java
OptionalDouble average = Stream.<String>empty()
    .mapToDouble(Double::parseDouble)
    .average();
~~~

**Answer:** `OptionalDouble.empty()`. Do not call `getAsDouble()` without checking. If using `orElse(0.0)`, that is an application fallback policy.

### Exercise 5 — Int Overflow

Given **`Integer.MAX_VALUE`** and `1`, what will `IntStream.sum()` return?

**Answer:** **`-2147483648`** due to `int` arithmetic overflow. Use `mapToLong(Integer::longValue)` before summing to get **`2147483648L`**.

### Exercise 6 — Parsing Empty String

Why can the pipeline **`Stream.of("12","","4").mapToInt(Integer::parseInt).sum()`** fail?

**Answer:** `Integer.parseInt("")` throws `NumberFormatException`. Clarify whether empty strings should be skipped, assigned a default, or rejected with an error.

### Exercise 7 — `mapToInt` or `flatMapToInt`?

A `Batch` contains `List<Integer> items` and you want a stream of all numbers across multiple `Batch`es. What should you use?

**Answer:** **`flatMapToInt(batch -> batch.getItems().stream().mapToInt(Integer::intValue))`** if each `Batch` contributes multiple numbers. `mapToInt` returns only one `int` per `Batch`.

### Exercise 8 — Boxing

What type does **`IntStream.boxed()`** return?

**Answer:** **`Stream<Integer>`**. Use when a collector or generic API on wrapper objects is needed. If only sum/max/min are needed, stay in the primitive stream.

### Exercise 9 — Formatting `double` Results

Why don't `double` additions always return exact ideal decimal values?

**Answer:** binary floating-point representation has rounding error. For exact money, consider `BigDecimal` or `long` in minor units instead of `mapToDouble`.

### Exercise 10 — Mutable State and Parallelism

Is a mapper incrementing a shared `int` variable inside **`parallelStream().mapToInt(...)`** a reliable way to count elements?

**Answer:** no. There is a risk of data races and side-effect/optimization issues. Use **`count()`** or an appropriate collector/reduction.

### Exercise 11 — Calling Both `sum` and `average`

You create **`IntStream stream = products.stream().mapToInt(Product::getQuantity)`** and then call `sum()` and `average()` on the same stream. Is this valid?

**Answer:** no. `IntStream` was already consumed by `sum()`. Use **`summaryStatistics()`** in one pass or create a fresh Stream for the second pass.

### Exercise 12 — Filtering by Numeric Value

To count active users aged 18 or older:

~~~java
long count = users.stream()
    .filter(User::isActive)
    .mapToInt(User::getAge)
    .filter(age -> age >= 18)
    .count();
~~~

**Answer:** the first `filter` inspects objects; `mapToInt` converts to `int` age; the second `filter` inspects `int`; `count` returns `long`. This illustrative snippet requires `User` and `users` to be declared.

### Exercise 13 — `long` to `int`

You need to convert a `long` to `int` while detecting overflow. What is clearer than a cast?

**Answer:** **`Math.toIntExact(longValue)`** throws `ArithmeticException` when the value is outside `int` range.

### Exercise 14 — `NaN`

A measurement can be `Double.NaN`. Is **`DoubleStream.average().isPresent()`** sufficient to confirm the value is finite?

**Answer:** no. `OptionalDouble` can hold `NaN`. If finite numbers are required, check **`Double.isFinite(...)`** per your data policy.

### Exercise 15 — Checking API Types

You already have an **`IntStream`**. Should you call `Stream<T>`'s **`mapToInt`** to multiply each value by 2?

**Answer:** unnecessary. On `IntStream`, use **`map(n -> n * 2)`**; it still returns an `IntStream`.

## 25. Numeric Pipeline Design Checklist

**Before mapping:**

- Is the input currently `Stream<T>`, `IntStream`, `LongStream`, or `DoubleStream`?
- Does one input element map to **one** number or **multiple** numbers?
- Is the right output value type `int`, `long`, `double`, or `BigDecimal`?
- Can there be nulls, blank strings, invalid strings, or out-of-range numbers?
- Can the mapper throw exceptions or carry side effects?

**Inside the pipeline:**

- Use `mapToInt`/`Long`/`Double` with a mapper returning the right primitive.
- Place `filter` in the proper position to exclude data according to policy.
- Never reuse a `Stream` or primitive stream after a terminal operation.
- Avoid intermediate boxing if the only goal is numeric aggregation.
- If multiple statistics are needed in one pass, consider `summaryStatistics()`.
- Be careful with type conversions before vs. after operations that can overflow.
- Avoid shared mutable state in parallel streams.

**After computing:**

- Are empty results handled properly via `OptionalInt`/`Long`/`Double`?
- Does `double` data require checking for `NaN`/`Infinity`?
- Do monetary amounts require decimal exactness?
- Do you need to return to an object Stream via `boxed`/`mapToObj`?
- Do stdout and tests use an explicit locale when formatting numbers?
- Test cases: empty data, single element, null, bad input, `int`/`long` boundary values, and `double` precision.

## Summary

**`mapToInt`**, **`mapToLong`**, and **`mapToDouble`** are intermediate operations on **`Stream<T>`** that map each object to a primitive value, producing **`IntStream`**, **`LongStream`**, and **`DoubleStream`** respectively. They accept **`ToIntFunction`**, **`ToLongFunction`**, and **`ToDoubleFunction`**, compatible with lambdas or method references having the corresponding return type.

Primitive streams make code for sums, averages, extrema, and statistics clear while avoiding unnecessary boxing across numeric steps. However, you must still choose the right numeric domain: **`int`** can overflow, **`long`** also has limits, and **`double`** has rounding errors and special values. Operations returning **`Optional`** represent missing data; do not assign them an undocumented business meaning.

Use **`mapToInt`** when `int` is needed, **`mapToLong`** for `long`, and **`mapToDouble`** for `double`; stay in the primitive stream for further numeric calculations, use **`boxed()`/`mapToObj()`** when returning to objects, and use **`flatMapToInt`** when each input yields multiple numbers. Finally, remember that pipelines remain **lazy**, **single-use**, do not validate input data automatically, and do not make wrong-domain arithmetic accurate.

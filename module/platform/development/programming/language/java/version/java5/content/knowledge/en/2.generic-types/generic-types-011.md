# Restrictions on Primitive Types as Type Arguments

## 1. The problem: why is `List<int>` invalid?

Generics were added in **Java 5** to reuse classes, interfaces, and methods with different data types while still checking types at compile time. A fundamental rule that remains true in modern Java is: **generic type arguments must be reference types, not primitive types**.

```java
import java.util.ArrayList;
import java.util.List;

// List<int> numbers = new ArrayList<int>(); // LỖI BIÊN DỊCH

List<Integer> numbers = new ArrayList<>();   // ĐÚNG
numbers.add(10);                             // 10 được boxing thành Integer
int first = numbers.get(0);                  // Integer được unboxing thành int
```

Therefore, if you need a list holding integer values under the `List<E>` API, you write `List<Integer>`, not `List<int>`. The same rule applies to `Set<boolean>`, `Map<long, double>`, `Optional<int>`, or `Box<char>`: all of them are invalid declarations.

The key point is not that `int` cannot be stored or processed in Java. `int` still works normally with variables, method parameters, arrays, and operators. **The restriction only appears when using a primitive type in a generic type argument position.**

### Learning objectives

After this lesson, you will be able to:

1. Distinguish primitive types from reference types when passing type arguments to generics.
2. Map the eight primitive types to their wrapper classes and explain *autoboxing/unboxing*.
3. Recognize errors related to `null`, object comparison, overloading, and creating collections from primitive arrays.
4. Choose among `List<Integer>`, `int[]`, `IntStream`, and specialized APIs according to usage needs.
5. Design clear generic APIs without assuming `T` can be a primitive type.

## 2. How do primitive types and reference types differ?

Java has eight primitive types, used to represent values such as numbers, characters, or booleans. They are not objects of the corresponding wrapper classes. Conversely, `String`, `Integer`, `List<Integer>`, `int[]`, and programmer-defined classes are **reference types**.

| Primitive type | Corresponding wrapper | Valid generic argument |
| --- | --- | --- |
| `boolean` | `Boolean` | `List<Boolean>` |
| `byte` | `Byte` | `List<Byte>` |
| `short` | `Short` | `List<Short>` |
| `char` | `Character` | `List<Character>` |
| `int` | `Integer` | `List<Integer>` |
| `long` | `Long` | `List<Long>` |
| `float` | `Float` | `List<Float>` |
| `double` | `Double` | `List<Double>` |

Some concrete examples:

```java
// Các dạng sau không hợp lệ:
// List<double> temperatures;
// Set<char> letters;
// Map<int, boolean> flags;
// Optional<long> timestamp;

// Dùng wrapper cho đối số kiểu generic:
List<Double> temperatures = new ArrayList<>();
Map<Integer, Boolean> flags = new java.util.HashMap<>();
```

`void` is not a primitive value type to put into `List<void>`. The `Void` class exists in Java and can appear in generic APIs to express a result carrying no value, such as `CompletableFuture<Void>`; it does not make `void` a valid type argument.

### Easily confused exception: `int[]` is a reference type

An array containing primitive elements is still **an array object**, so the array type `int[]` itself is allowed as a generic argument:

```java
List<int[]> batches = new ArrayList<>(); // HỢP LỆ: E = int[]
batches.add(new int[] {1, 2, 3});
batches.add(new int[] {4, 5});

int[] firstBatch = batches.get(0);
System.out.println(firstBatch[1]); // 2
System.out.println(batches.size()); // 2 mảng, không phải 5 số nguyên
```

`List<int[]>` is a **list of `int` arrays**, not a list with element type `int`. Those are two data structures with different semantics.

## 3. This restriction comes from Java's generics model

Java uses **type erasure** for generics: the compiler checks the consistency of type arguments and type bounds; when generating bytecode, most type parameters are replaced by their bounds (or `Object` if unbounded). When needed, the compiler inserts casts and bridge methods to preserve polymorphic behavior.

In the current generics model, `T` represents a **reference type**; the compiler does not create a specialized `Box<int>` version storing `int` directly just because a caller passes an `int` value. Therefore:

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

Box<Integer> number = new Box<>(42); // Hợp lệ
// Box<int> invalid = new Box<int>(42); // Không hợp lệ
```

The call `new Box<>(42)` above is valid because `42` is converted to `Integer` to match the `Box<Integer>` type that the compiler infers from context. **Type inference does not remove the restrictions of generics.**

For generic methods, the rule is the same:

```java
static <T> T identity(T value) {
    return value;
}

int result = identity(7); // int -> Integer -> T -> Integer -> int
```

At the call site, Java automatically boxes `7` into `Integer` and then automatically unboxes the return value into `int`; that **does not mean** `T` has been substituted with the primitive type `int`.

Because each boxing/unboxing expression can introduce extra operations or potential errors, API designers need to be aware that this conversion is taking place.

## 4. Wrappers, autoboxing, and unboxing since Java 5

Wrapper classes (`Integer`, `Long`, `Double`, ...) provide corresponding reference types for primitive values. Java 5 also introduced **autoboxing** (automatically converting primitives to wrappers) and **unboxing** (automatically extracting primitive values from wrappers), making generic collections more convenient to use.

```java
int primitive = 21;

Integer boxed = primitive; // Autoboxing: int -> Integer
int restored = boxed;      // Unboxing: Integer -> int

List<Integer> ages = new ArrayList<>();
ages.add(21);              // Tương đương boxing để gọi add(Integer)
ages.add(30);

int age = ages.get(0);     // Tự unboxing kết quả Integer
```

Where explicit conversion is needed, wrappers also provide useful APIs:

```java
int quantity = Integer.parseInt("125");     // String -> int
Integer object = Integer.valueOf("125");   // String -> Integer
long distance = Long.parseLong("4000");    // String -> long
double ratio = Double.parseDouble("0.75"); // String -> double
```

`parseInt` and `valueOf` have different return purposes: `parseInt` returns `int`, whereas `valueOf` returns `Integer`. Choose according to the contract of the API being called; there is no need to proactively wrap every primitive variable into a wrapper.

### `T extends Number` still does not accept `int`

Type bounds allow a method to work with multiple numeric classes:

```java
static <T extends Number> double average(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }
    double total = 0.0;
    for (T value : values) {
        total += value.doubleValue();
    }
    return total / values.size();
}

double a = average(List.of(1, 2, 3));       // List<Integer>
double b = average(List.of(1.5, 2.5, 3.5)); // List<Double>
```

`T` is `Integer` or `Double` (both subtypes of `Number`), not `int` or `double`. The method above illustrates working across numeric types in general; converting to `double` can lose precision for certain large values or problems requiring exact decimal arithmetic, so this algorithm should not be used for monetary calculations or large integers when exact precision is required.

> **Version note:** `List.of(...)` was introduced in Java 9; the `new ArrayList<>()` syntax has existed since Java 7. They remain common in modern Java. When you truly must compile on Java 5, replace them with `Arrays.asList(...)` and `new ArrayList<Integer>()` respectively. The rules for generic arguments, wrappers, and boxing/unboxing themselves have existed since Java 5.

## 5. Practical consequences: null, comparison, and overloading

Using `Integer` instead of `int` is not just a syntactic difference. Wrappers are reference types, can hold `null`, and have object semantics.

### 5.1. Unboxing `null` causes `NullPointerException`

```java
List<Integer> scores = new ArrayList<>();
scores.add(null); // ArrayList cho phép null

Integer maybeScore = scores.get(0); // Hợp lệ: nhận null
// int score = maybeScore;          // Ném NullPointerException khi chạy
```

This risk also arises with wrappers inside a `Map`, API return values, or expression results:

```java
Map<String, Integer> stock = new java.util.HashMap<>();
stock.put("book", 4);

// int pencils = stock.get("pencil"); // get trả về null -> unboxing lỗi

int pencils = stock.getOrDefault("pencil", 0); // An toàn trong trường hợp thiếu khóa
```

`getOrDefault` only uses the fallback value when the key **has no mapping**; if the map contains the key with a `null` value, the result can still be `null` and unboxing will still fail. When the contract permits storing `null`, check explicitly:

```java
Integer count = stock.get("book");
if (count != null) {
    int available = count;
    System.out.println(available);
}
```

Collections created with `List.of(...)` do not accept `null` elements, but you cannot infer that every `List<Integer>` contains no `null`s. Clarify the null policy at API boundaries.

### 5.2. Use `.equals` to compare wrapper values

For two primitive variables, `==` compares values. For two `Integer` reference variables, `==` checks whether they point to the same object:

```java
Integer left = Integer.valueOf(1000);
Integer right = Integer.valueOf(1000);

System.out.println(left.equals(right)); // true: cùng giá trị
// left == right so sánh danh tính đối tượng; không dùng để so sánh số

int x = left;
int y = right;
System.out.println(x == y);             // true: so sánh hai int
```

Some wrappers may be reused via caching mechanisms, so testing `==` on some small values occasionally returns `true`; never rely on that behavior to write logic. Use `equals` (when guaranteed non-null), `Objects.equals(left, right)` (if null is possible), or compare after null-checked unboxing.

### 5.3. `List<Integer>.remove(int)` removes by index

An easy mistake to make is confusing primitive `int` with an `Integer` object in overloaded methods:

```java
List<Integer> values = new ArrayList<>(List.of(10, 20, 30));

values.remove(1);                    // Gọi remove(int index): xóa phần tử 20
System.out.println(values);          // [10, 30]

values.remove(Integer.valueOf(10));  // Gọi remove(Object): xóa giá trị 10
System.out.println(values);          // [30]
```

The reason is that `List` has both `remove(int index)` and `remove(Object o)`. An `int` expression selects the index-based overload; passing `Integer` selects the object-taking overload. When reading or maintaining code, clearly distinguish removing by position from removing by value.

## 6. `Arrays.asList(int[])` does not produce a `List<Integer>`

`Arrays.asList` is a generic method taking elements of type `T`. If you pass **an `int[]` array**, that array is treated as a single object of reference type `int[]`, meaning **one element** of the list:

```java
int[] raw = {3, 5, 8};

List<int[]> oneArray = java.util.Arrays.asList(raw);
System.out.println(oneArray.size()); // 1
System.out.println(oneArray.get(0)[1]); // 5

// List<Integer> wrong = java.util.Arrays.asList(raw); // Không hợp lệ
```

By contrast, when passing individual `int` values, the method is inferred with `T = Integer` via boxing:

```java
List<Integer> threeNumbers = java.util.Arrays.asList(3, 5, 8);
System.out.println(threeNumbers.size()); // 3
```

When wanting to convert **all elements of an `int[]` array** into a `List<Integer>`, you can iterate and box each element:

```java
int[] raw = {3, 5, 8};
List<Integer> boxed = new ArrayList<>(raw.length);

for (int n : raw) {
    boxed.add(n);
}

System.out.println(boxed); // [3, 5, 8]
```

Or since Java 8, use streams:

```java
List<Integer> boxed = java.util.Arrays.stream(raw)
        .boxed()
        .collect(java.util.stream.Collectors.toList());
```

`boxed()` marks the exact step converting from an `IntStream` carrying `int` values to a `Stream<Integer>` carrying wrappers. This step is convenient when an API genuinely requires `List<Integer>`, but is unnecessary if the task is simply summing, filtering, or computing statistics directly on primitive numbers.

## 7. Performance and memory: choosing the right data structure

Type safety does not guarantee identical storage and execution costs. An `int[]` array holds primitive integer elements, whereas `List<Integer>` stores references to `Integer` objects (actual memory layout and specific optimizations depend on the JVM). When processing large data volumes, creating or retaining wrappers can increase allocations, garbage collection pressure, and memory usage.

| Option | Elements or result | When to use | What to keep in mind |
| --- | --- | --- | --- |
| `int[]` | `int` values | Large numeric datasets, index-based access, memory control needed | Fixed size; manage add/remove operations yourself |
| `List<Integer>` | `Integer` wrappers | Need collection APIs, resizing, interoperating with generic APIs | Involves boxing/unboxing, may contain `null` depending on implementation |
| `IntStream` | Stream of `int` values | Filtering, transforming, statistics, and aggregating integers | Stream can only be consumed once; not a storage collection |
| `OptionalInt` | Presence or absence of one `int` value | Returning a numeric result that may be absent | Not interchangeable with `Optional<Integer>` in type and API |
| `IntUnaryOperator`, `IntPredicate` | Functions taking `int` | Repeated numeric computation callbacks | Specialized for `int` only; does not replace all generic types |

Do not assume streams are always faster than loops. For performance-sensitive tasks, measure on real data and environments; prefer clear APIs first, then optimize bottlenecks that have been identified.

### 7.1. Streams specialized for primitive types

Java 8 added `IntStream`, `LongStream`, and `DoubleStream` along with operations specialized for each numeric kind. They enable pipelines of operations without boxing **every element just to pass through a `Stream<Integer>`**:

```java
import java.util.Arrays;
import java.util.OptionalInt;

int[] prices = {10, 25, 15, 30};

int sum = Arrays.stream(prices)
        .filter(p -> p >= 15)
        .sum(); // 25 + 15 + 30 = 70

OptionalInt maximum = Arrays.stream(prices).max();
int maxOrZero = maximum.orElse(0);

System.out.println(sum);       // 70
System.out.println(maxOrZero); // 30
```

`OptionalInt` represents an `int` value that may or may not be present, such as the `max()` result of an empty stream. `orElse(0)` is the example's default choice; in real business logic, the default value must have appropriate meaning, or use `isPresent()` / `orElseThrow()` to distinguish missing data.

With an existing `Stream<Integer>`, you can switch to primitive numeric processing when needed:

```java
List<Integer> ages = List.of(18, 25, 30);
int total = ages.stream().mapToInt(Integer::intValue).sum();
```

Elements in `ages` are still wrappers; `mapToInt` only switches subsequent processing steps to `IntStream`. Additionally, `int` summation can still overflow. If the sum is expected to exceed `int` limits, convert to `long` before summing:

```java
long safeSum = ages.stream().mapToLong(Integer::longValue).sum();
```

`long` increases the representation range, yet it also has limits; do not treat it as a solution for arbitrarily large data magnitudes.

### 7.2. Functional interfaces specialized for primitives

Functional APIs in Java 8 include forms such as `IntPredicate`, `IntConsumer`, `IntFunction<R>`, `ToIntFunction<T>`, `IntSupplier`, and `IntUnaryOperator` to explicitly express taking/returning a primitive type:

```java
import java.util.function.IntPredicate;
import java.util.function.IntUnaryOperator;

IntPredicate even = n -> n % 2 == 0;
IntUnaryOperator square = n -> n * n;

System.out.println(even.test(8));       // true
System.out.println(square.applyAsInt(5)); // 25
```

The difference compared to `Predicate<Integer>` or `Function<Integer, Integer>` is that these types have methods taking/returning `int` directly, reducing boxing overhead at the functional interface when operations use specialized streams. However, `n * n` can still overflow `int` if `n` is large.

## 8. Designing generic APIs when dealing with primitive data

### 8.1. When the contract requires a generic collection

Use the corresponding wrapper and design a clear signature:

```java
static void addAllScores(List<? super Integer> target, int[] incoming) {
    for (int score : incoming) {
        target.add(score); // Mỗi score boxing thành Integer
    }
}

List<Number> history = new ArrayList<>();
addAllScores(history, new int[] {7, 8, 9});
```

`? super Integer` allows passing `List<Integer>`, `List<Number>`, or `List<Object>` as the destination. This case shows that generics remain reusable when **the input is a primitive array**; only the values added to the collection need boxing.

### 8.2. When processing pure numeric sequences

If a generic collection API is not needed, consider accepting `int[]` or `IntStream` directly:

```java
static long sumAsLong(int[] data) {
    long result = 0;
    for (int value : data) {
        result += value;
    }
    return result;
}
```

This method uses no generic type arguments and requires no wrapper creation. It fits when requirements only involve `int`. In return, it does not automatically handle `long[]` or `double[]`; when there is a real need to support multiple primitive types, consider purposeful overloads or specialized APIs rather than assuming `<T>` can accept all types.

### 8.3. Do not confuse `List<Integer>` with `List<Number>`

Even after moving from `int` to `Integer`, Java generics remain **invariant**:

```java
List<Integer> ints = List.of(1, 2, 3);
// List<Number> nums = ints; // Không hợp lệ

List<? extends Number> readable = ints; // Hợp lệ: đọc dạng Number
Number first = readable.get(0);
```

This rule is independent of the primitive type restriction. `Integer` is a subtype of `Number`, yet `List<Integer>` is not a subtype of `List<Number>`. Signatures using wildcards (`? extends Number`, `? super Integer`) allow broadening accepted collection types in safe read/write directions.

## 9. Complete example: from `int[]` to a generic API when needed

The following Java 9+ program combines primitive numeric processing with a conversion step to a generic collection. Summation is performed directly on `int[]`; only when a `List<Integer>` is needed to use a collection API does the program box the elements:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.OptionalInt;

public class PrimitiveGenericExample {
    static long sumAsLong(int[] values) {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    static <T> T first(List<T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }
        return values.get(0);
    }

    public static void main(String[] args) {
        int[] raw = {4, 8, 12};

        System.out.println(sumAsLong(raw)); // 24

        OptionalInt max = Arrays.stream(raw).max();
        System.out.println(max.orElse(0));  // 12

        List<Integer> boxed = new ArrayList<>();
        for (int value : raw) {
            boxed.add(value); // int -> Integer
        }

        Integer object = first(boxed);
        int primitive = object; // Integer -> int

        System.out.println(primitive); // 4
        System.out.println(boxed);     // [4, 8, 12]
    }
}
```

In this example, `first` is genuinely parameterized with `Integer`, whereas `sumAsLong` accepts an `int[]` array directly. Both methods are valid, yet have different data contracts: one is reusable across many reference types, while the other specializes in primitive numbers.

## 10. Selection checklist and pitfalls to avoid

| Question | How to handle |
| --- | --- |
| Want to write `List<int>` to store a sequence of integers? | Use `List<Integer>` when a collection is needed, or `int[]` when a primitive array is needed. |
| Want to use `Map<long, double>`? | Use `Map<Long, Double>`; consider boxing overhead if dealing with large numeric datasets. |
| Want to pass `int` to `<T> T identity(T)`? | Allowed at call site via boxing, but `T` is the wrapper type, not `int`. |
| Want to use `List<int[]>`? | Valid if you genuinely need **a list of arrays**; each list element is an array. |
| Want `Arrays.asList(rawIntArray)` to become `List<Integer>`? | Not possible; iterate to box elements or use `Arrays.stream(raw).boxed()`. |
| Hit `NullPointerException` when getting `int` from `Map<K, Integer>`? | Check whether the wrapper result is `null` before unboxing. |
| Want to perform many numeric operations while limiting boxing? | Consider `int[]`, `IntStream`, `LongStream`, `DoubleStream`, and primitive-specialized functional interfaces. |
| Want to compare two `Integer`s? | Compare values with `equals` or after safe unboxing; do not rely on `==` between two references. |

### Self-check questions

**1. Does `List<int[]>` violate the rule "generics only accept reference types"?**

No. `int[]` is a reference type referring to an array object; only the **elements inside the array** are primitive types.

**2. When calling `identity(5)` with `<T> T identity(T value)`, is `T` equal to `int`?**

No. The compiler uses boxing to `Integer` so the call matches the reference type parameter. If the result is assigned to `int`, Java automatically unboxes it.

**3. Why can `List<Integer>` throw an error when assigning an element to `int`?**

Because a wrapper inside a collection can be `null` (depending on the collection and how it was populated). Unboxing `null` throws `NullPointerException`.

**4. Why doesn't `Arrays.asList(new int[] {1, 2})` return `List<Integer>`?**

Because the call receives one argument of type `int[]` and infers `T = int[]`, so the created list contains **one array**. `Arrays.asList(1, 2)` is what gives a list of two `Integer`s after boxing.

**5. If the task is only summing one million `int` values, is it mandatory to convert to `List<Integer>`?**

No. You can iterate over `int[]` or use `IntStream` to process directly; only box when interacting with APIs that require wrappers or generic collections.

## Conclusion

In Java from version 5 to today, **generic type arguments must be reference types**. `List<int>` is invalid, whereas `List<Integer>` is valid thanks to wrapper classes. Autoboxing/unboxing makes working with generic APIs more convenient, yet can incur processing overhead and `NullPointerException` risks. For numeric data, choose `int[]`, wrapper collections, or primitive-specialized APIs according to purpose; keep type contracts and conversion boundaries clear so code is both reusable and maintainable.

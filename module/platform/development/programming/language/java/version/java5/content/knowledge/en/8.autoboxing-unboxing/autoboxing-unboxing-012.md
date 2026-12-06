# Allocation and Unboxing Overhead in Loops

In Java, primitive types like `int` store numeric values directly, whereas `Integer` is a reference type wrapping an `int` value. Since Java 5, **autoboxing** allows converting `int` to `Integer` implicitly; **unboxing** converts `Integer` back to `int`. This feature is still widely used in modern Java, especially when working with generic collections such as `List<Integer>` or `Map<Integer, Long>`.

In a loop running many times, a seemingly harmless conversion can lead to object creation, indirect memory access, or pressure on the garbage collector (GC). However, **you must not assume every boxing allocates a new object**: `Integer.valueOf` has caching and the JIT can eliminate some allocations. You must distinguish what is written in source code from the actual cost after JVM optimization.

**Version scope:** autoboxing and unboxing have existed since Java 5; several supporting APIs in this lesson such as `IntStream` (Java 8) and `List.of` (Java 9) are used to illustrate how to apply this knowledge in modern Java.

## 1. Recognizing boxing and unboxing in loops

Consider summing the elements of an `int[]` array:

```java
int[] numbers = {10, 20, 30};

long sum = 0;
for (int number : numbers) {
    sum += number;
}
System.out.println(sum); // 60
```

Here, both `number` and the accumulator variable `sum` are primitive types. Addition does not need to create `Integer` or call `intValue()`.

Replacing `sum` with `Integer` changes the implicit conversions:

```java
int[] numbers = {10, 20, 30};

Integer sum = 0;
for (int number : numbers) {
    sum += number;
}
System.out.println(sum); // 60
```

Semantically, the statement `sum += number` is roughly equivalent to:

```java
Integer sum = Integer.valueOf(0); // boxing
for (int number : numbers) {
    int oldValue = sum.intValue();             // unboxing
    int newValue = oldValue + number;          // cộng int
    sum = Integer.valueOf(newValue);           // boxing trở lại
}
```

The conversion sequence repeats per element:

```text
Integer sum
    |
    | unboxing: intValue()
    v
  int + number
    |
    | boxing: Integer.valueOf(...)
    v
Integer sum (cho lần lặp kế tiếp)
```

In a short example, the result is still right and the difference is usually negligible. On a processing path of millions of records, the accumulator variable's type can affect CPU, memory, and GC.

**Practical guideline:** if a variable is used for counting, summing, or arithmetic updates and does not need to represent `null`, prefer `int`, `long`, `double`, or the corresponding primitive type.

## 2. What costs can arise?

| Operation | What happens semantically | Potential impact |
| --- | --- | --- |
| `int x = 10;` | Uses primitive value | No wrapper object needed |
| `Integer x = 10;` | Boxing via `Integer.valueOf(10)` | Typically fetches a cached object; do not conclude a new allocation occurs |
| `Integer x = largeValue;` | Boxing via `Integer.valueOf(largeValue)` | May create a wrapper if the value is uncached and JIT does not eliminate allocation |
| `int x = boxedValue;` | Unboxing via `intValue()` | Needs to read value from wrapper; throws `NullPointerException` if reference is `null` |
| `boxedSum += x;` | Unboxing, addition, re-boxing | Repeated conversions; may entail allocation and GC |

### 2.1. Allocation and garbage collection costs

When a value is boxed into a new object, the JVM must allocate memory for that object. Short-lived wrappers can increase allocation rate and cause GC to process more objects. The impact depends on processing rate, garbage collector, heap configuration, and JIT optimization capabilities.

`Integer.valueOf(int)` is required to cache at least values from **-128 to 127** per the Java specification; implementations may cache more. Thus, a loop using only small values can show very different allocation metrics from a loop using large values. You should not rely on caching to design algorithms or measure performance.

Modern JVM JITs can also perform **escape analysis** and **scalar replacement** to eliminate objects that do not need independent existence. For instance, an `Integer` only used as an internal intermediate variable is sometimes optimized into primitive operations. However, this is a context-dependent optimization capability, not a guarantee of the Java language. Objects stored into collections, returned outside the optimized scope, or passing through code hard to analyze may still require allocation.

### 2.2. Memory access costs

Consider the following two structures:

```java
int[] primitiveValues = {100, 200, 300};
Integer[] boxedValues = {100, 200, 300};
```

- `int[]` stores the `int` values directly inside the same array.
- `Integer[]` stores **references** to `Integer`; the wrapper objects typically reside in separate memory locations.

When traversing sequentially, `int[]` generally has advantages in memory usage and data contiguity. `Integer[]` can cause many indirect accesses, reducing CPU cache efficiency. The exact size of objects, references, and arrays depends on the JVM, memory alignment, and compressed references configuration, so one should not fix a single byte number for every system.

### 2.3. Unboxing does not mean allocation

The `Integer -> int` conversion itself **creates no new wrapper**. The primary costs are extracting the value, potential indirect access, and `null` checks. Allocation cost in loops typically stems from **re-boxing**, creating wrapper elements, or building object-storing structures.

Example:

```java
List<Integer> values = List.of(10, 20, 30);
long total = 0;

for (int value : values) { // mỗi phần tử Integer được unbox sang int
    total += value;        // total vẫn là long nguyên thủy
}
```

This loop performs unboxing on each element without boxing the accumulator variable. The `Integer` objects in `values` were already created before iteration began.

## 3. Common pitfalls

### 3.1. Using a wrapper as a counter or sum variable

```java
// Không phù hợp cho vòng lặp tính toán lớn:
Integer count = 0;
for (int i = 0; i < 1_000_000; i++) {
    count++; // unbox -> cộng -> box
}

// Phù hợp hơn:
int countPrimitive = 0;
for (int i = 0; i < 1_000_000; i++) {
    countPrimitive++;
}
```

The design flaw here is that the wrapper brings no benefit: the counter does not need `null`, nor does it pass into an API taking `Integer` on every iteration.

### 3.2. Unboxing `null` values

```java
List<Integer> values = new ArrayList<>();
values.add(3);
values.add(null);
values.add(5);

int total = 0;
for (int value : values) {
    total += value; // NullPointerException tại phần tử null
}
```

Declaring `int value` forces the JVM to unbox each `Integer` element. When `null` needs handling, state the business rule explicitly:

```java
long total = 0;
for (Integer value : values) {
    if (value == null) {
        continue; // Chỉ dùng nếu nghiệp vụ cho phép bỏ qua giá trị thiếu
    }
    total += value; // unbox sau khi đã kiểm tra null
}
```

If `null` is invalid data, a better choice is rejecting the input or throwing an error with a clear message rather than silently skipping it.

### 3.3. Repeated boxing when putting numbers into a collection

```java
List<Integer> ids = new ArrayList<>();
for (int id = 0; id < 100_000; id++) {
    ids.add(id); // int -> Integer để lưu vào List<Integer>
}
```

`List<Integer>` must hold references because current Java generic types do not accept `List<int>`. Therefore, when each value needs to be stored in `List<Integer>`, boxing is part of the data structure and cannot be eliminated merely by changing the `id` variable to type `int`.

If the need is processing sequential numbers without keeping a collection, you can use `int[]` or primitive streams:

```java
long sum = IntStream.range(0, 100_000)
        .asLongStream()
        .sum();
```

`IntStream` is a modern Java API supporting operations on `int` without boxing each element. However, Stream itself has orchestration overhead; a simple `for` loop can be faster in some cases. Choose based on clarity and measured data.

### 3.4. Using wrapper arithmetic while forgetting overflow risk

```java
Integer total = 0;
for (int value : numbers) {
    total += value; // phép cộng thực hiện trên int, vẫn có thể overflow
}
```

`Integer` does not enlarge the value range compared to `int`. If the sum can exceed `int` limits, use `long` right away for the accumulator variable:

```java
long total = 0L;
for (int value : numbers) {
    total += value;
}
```

If `long` overflow detection is needed, use `Math.addExact` when suited to error-handling requirements.

## 4. Optimizing loops according to data needs

| Case | Approach to consider | Note |
| --- | --- | --- |
| Summing or counting from `int[]` | `int`/`long` for accumulator variable | No re-boxing on each step |
| Iterating an existing `List<Integer>` | `for (Integer value : list)` and unbox when needed | Check `null` per the data contract |
| Processing many consecutive integers | `int[]`, `IntStream` | Avoid creating intermediate `List<Integer>` if unnecessary |
| Interfacing with APIs using generic collections | Keep `List<Integer>` or `Map<Integer, ...>` at API boundary | Wrapper cost may be necessary |
| Accumulating across many keys with `Map<Integer, Long>` | Consider data organization and update frequency | `merge`, `compute` may involve boxing/unboxing; measure before optimizing |
| Data with a "no value" state | Use wrapper when `null` carries clear meaning | Do not arbitrarily substitute 0 |

An often effective design pattern is **keeping primitive data in compute-heavy sections and boxing at API boundaries that genuinely require wrappers**.

Example of converting from `List<Integer>` to a primitive sum:

```java
List<Integer> values = List.of(12, 24, 36);

// Vòng lặp rõ ràng, không boxing biến total:
long total = 0L;
for (Integer value : values) {
    total += value; // một lần unboxing cho mỗi phần tử
}

// Cách diễn đạt bằng Stream, cũng unbox dữ liệu ở đầu pipeline:
long streamTotal = values.stream()
        .mapToLong(Integer::longValue)
        .sum();
```

Both approaches compute a sum of `72` for a list without `null`. Having `mapToLong` switch the pipeline to a primitive stream lets subsequent operations use `long`. One should not declare Stream style always faster or always slower than a `for` loop.

## 5. Measuring cost properly with JMH

Measuring performance on the JVM must account for JIT warmup, dead-code elimination, data representativeness, and GC noise. A single-run `System.nanoTime()` loop is usually not reliable enough. **JMH (Java Microbenchmark Harness)** supports warmup, repeated measurements, JVM forking, and profilers.

The following example compares two pairs: (1) an `int` accumulator versus `Integer` over the same `int[]`; (2) reading `int[]` versus `Integer[]` using the same `long` accumulator. Data is prepared before measurement time:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(2)
public class BoxingLoopBenchmark {
    @Param({"10000"})
    public int size;

    private int[] primitiveValues;
    private Integer[] boxedValues;

    @Setup(Level.Trial)
    public void setup() {
        primitiveValues = new int[size];
        boxedValues = new Integer[size];
        for (int i = 0; i < size; i++) {
            int value = i % 1_000;
            primitiveValues[i] = value;
            boxedValues[i] = value;
        }
    }

    @Benchmark
    public int primitiveAccumulator() {
        int sum = 0;
        for (int value : primitiveValues) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public int boxedAccumulator() {
        Integer sum = 0;
        for (int value : primitiveValues) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public long primitiveArrayRead() {
        long sum = 0;
        for (int value : primitiveValues) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public long boxedArrayRead() {
        long sum = 0;
        for (Integer value : boxedValues) {
            sum += value;
        }
        return sum;
    }
}
```

This is sample code using the JMH library; project dependency declarations and JMH runner configuration are required to execute it. You can use JMH's GC profiler (for example the `-prof gc` option) to observe allocated bytes per benchmark invocation alongside average time.

When interpreting results, note:

1. **`primitiveAccumulator` vs. `boxedAccumulator`:** if the JIT eliminates the intermediate wrapper, results may be close; if the wrapper must exist, time and allocation may increase.
2. **`primitiveArrayRead` vs. `boxedArrayRead`:** differences include indirect access, memory layout of data, and unboxing; the entire discrepancy cannot be attributed solely to the `intValue()` instruction.
3. **Pre-existing benchmark data:** the cost of creating `Integer[]` in `setup()` is not included in `boxedArrayRead`'s measured time. If the real application must build a wrapper list per request, benchmark the data preparation stage as well.
4. **Results are environment-dependent:** JDK/JVM version, CPU architecture, GC mode, data size, and value patterns can all alter conclusions.

Avoid optimizing by replacing all wrappers with primitives without considering the API or `null` semantics; identify hot loops via profiling, optimize the right places, and re-measure under realistic load.

## 6. Practical scenario

A service receives valid numeric codes from a data source and needs to compute their sum many times per second. Initial code:

```java
public static Integer calculateTotal(int[] codes) {
    Integer total = 0;
    for (int code : codes) {
        total += code;
    }
    return total;
}
```

Improved code when the sum may exceed `int` limits and the business interface permits returning `long`:

```java
public static long calculateTotal(int[] codes) {
    long total = 0L;
    for (int code : codes) {
        total += code;
    }
    return total;
}
```

The new version uses a primitive accumulator variable, avoiding the unboxing/boxing sequence on each iteration and expanding the sum's value range. This is an **API return type** change, so in production code callers and compatibility contracts must be checked before applying.

Self-check:

1. Why does `for (int x : listOfInteger)` involve unboxing without necessarily creating new `Integer`s?
2. In the expression `Integer total = 0; total += 200;`, which operation is unboxing and which is boxing?
3. Why can you not conclude the number of allocated objects merely by counting occurrences of `Integer.valueOf` in source code?
4. When should `List<Integer>` be kept even though `int[]` is usually more memory-efficient?

**Suggested answers:** (1) extracts primitive values from existing wrappers; (2) `intValue()` before addition, `valueOf(...)` after addition; (3) due to caching and JIT optimizations; (4) when the API contract, collection operations, or data semantics genuinely require reference types.

## Key takeaways

- Boxing in loops **can** increase allocation and GC; unboxing by itself creates no new objects, yet can cause `NullPointerException` and indirect data access.
- Use primitive types for accumulators, counters, and compute-heavy data when `null` is not needed.
- `List<Integer>` and `Integer[]` have different memory characteristics from `int[]`; prioritize appropriate data design before micro-optimizing.
- `Integer.valueOf` caching and JIT optimizations make actual costs vary; use profilers and JMH to verify hypotheses.

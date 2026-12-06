# Loop String Concatenation Costs and Proper Benchmarking

String concatenation using the `+` operator is very readable when joining a small, fixed number of components. However, when accumulating results over many loop iterations, an expression such as `result += part` usually has to create a new result string and copy the existing content on every iteration. The total amount of copied data can grow quadratically with the number of elements.

`StringBuilder` is a mutable API introduced in Java 5 that solves this accumulation pattern with an expandable buffer: each element is appended to the end, the buffer only needs to expand when capacity is insufficient, and then the application converts the result to a `String` once at the end. Even so, you should not replace every `+` concatenation with a builder. Short, fixed concatenation expressions are usually already well optimized by the compiler/runtime.

To choose the right way to write code, you need to understand the cost relative to data size and measure using controlled benchmarks. For Java microbenchmarks, `JMH` is a more appropriate tool than a hand-written loop around `System.nanoTime()`.

## 1. Cost of concatenation inside a loop

Consider the example of accumulating names from an array:

```java
String result = "";
for (String part : parts) {
    result += part;
}
```

Each loop iteration creates a new value from the entire current `result` and `part`. The old string is immutable, so it cannot grow in place. If there are N elements with an average length of M characters, the amount of characters to process can be approximately:

\[
M(1 + 2 + \ldots + N)
= M\frac{N(N+1)}{2}
= O(MN^2)
\]

This is a cost model for understanding trends, not the exact number of allocated bytes for every JDK. Individual element lengths, string representation, JIT optimizations, and object allocation affect actual measurements.

Example with 5 elements:

```text
Vòng 1: ""          + "A"  -> "A"
Vòng 2: "A"         + "BB" -> "ABB"
Vòng 3: "ABB"       + "C"  -> "ABBC"
Vòng 4: "ABBC"      + "DD" -> "ABBCDD"
Vòng 5: "ABBCDD"    + "E"  -> "ABBCDDE"
```

At each iteration, the accumulated prefix must be included in the new result. As N increases, the total prefix processed grows faster than the total number of input characters.

## 2. Why is StringBuilder suitable for accumulation?

`StringBuilder` holds content in a mutable buffer. `append()` adds data to the end; if the buffer has enough space, there is no need to create a new accumulated string on every iteration. When exceeding capacity, the builder expands the buffer and continues:

```java
StringBuilder builder = new StringBuilder();
for (String part : parts) {
    builder.append(part);
}
String result = builder.toString();
```

With a total of L input characters, the append process usually has cost proportional to L, plus the cost of buffer expansions and copies. This is amortized growth behavior: not every single append has strict constant cost, but the total expansion cost is spread across many appends.

If the approximate result size is known, initial capacity can be provided:

```java
StringBuilder builder = new StringBuilder(estimatedCharacters);
for (String part : parts) {
    builder.append(part);
}
String result = builder.toString();
```

Estimating capacity can reduce the number of expansions and the amount of data that must be copied when growing the buffer. You do not need to guess with absolute precision; a reasonable estimate is usually sufficient. Avoid allocating an overly large buffer when results are typically small, as that retains unnecessary memory.

## 3. Not every + concatenation needs StringBuilder

For expressions with a fixed number of components:

```java
String message = "User " + userId + " has " + count + " tasks";
```

this is usually readable and appropriate. The compiler can combine concatenations in a single expression into one result creation; there is no need to manually write a builder just to replace a short expression.

Since Java 9, javac typically compiles string concatenation via `invokedynamic` and `StringConcatFactory` using the mechanism standardized in JEP 280. Older JDKs typically translate concatenation into a chain of builder operations. Both approaches aim to optimize concatenation within an expression.

Optimizing a concatenation expression does not mean the compiler automatically transforms every `result += part` loop into a single builder living across all iterations. Each iteration still creates a new accumulated value according to immutable string semantics. Therefore, when accumulating a non-fixed number of elements, `StringBuilder` remains the clear choice.

Practical rules:

| Situation | Approach to start with |
| --- | --- |
| Joining a few fixed values in one expression | `+` operator |
| Concatenating content in a loop | `StringBuilder` |
| Building strings across multiple branches or steps | `StringBuilder` if more readable |
| Joining elements with a delimiter | `String.join()` or `StringJoiner` if suitable |
| Needing locale or precision formatting for numbers/dates | `Formatter` or dedicated formatting API |

`String.join()` and `StringJoiner` have existed since Java 8. They fit delimited element-joining problems; they do not replace every case requiring step-by-step content control.

## 4. Comparing three accumulation approaches

Suppose the input is an existing String array and we need to produce a single String containing all elements in order:

```java
static String concatenateWithPlus(String[] parts) {
    String result = "";
    for (String part : parts) {
        result += part;
    }
    return result;
}

static String concatenateWithBuilder(String[] parts) {
    StringBuilder result = new StringBuilder();
    for (String part : parts) {
        result.append(part);
    }
    return result.toString();
}

static String concatenateWithCapacity(
        String[] parts, int estimatedCharacters) {
    StringBuilder result =
            new StringBuilder(estimatedCharacters);
    for (String part : parts) {
        result.append(part);
    }
    return result.toString();
}
```

All three methods perform the same task and preserve order. When benchmarking, ensure inputs and outputs are equivalent; if one method adds a delimiter, filters null elements, or formats data differently from another, the measured results are no longer a fair comparison.

### 4.1. What should capacity be based on?

You can sum the total input length before creating the builder:

```java
static int totalLength(String[] parts) {
    int total = 0;
    for (String part : parts) {
        int partLength = part == null ? 4 : part.length();
        if (total > Integer.MAX_VALUE - partLength) {
            throw new IllegalArgumentException("Combined text is too large");
        }
        total += partLength;
    }
    return total;
}

static String concatenateWithExactCapacity(String[] parts) {
    StringBuilder result = new StringBuilder(totalLength(parts));
    for (String part : parts) {
        result.append(part);
    }
    return result.toString();
}
```

The length calculation function counts `null` as 4 characters because `append(String)` appends the text `"null"` for null elements. It also checks for overflow before adding; production code should still enforce an appropriate size limit to avoid requesting excessively large allocations. In addition, the pass to sum lengths also has a cost. If lengths are already known from schema, metadata, or reliable statistics, using that estimate directly can be cheaper than an extra pass.

It is not necessary to calculate exact total length before every concatenation. Measure both default-capacity builder and estimated-capacity builder to see whether pre-sizing matters on real workloads.

## 5. Cost is not just runtime duration

When comparing concatenation approaches, at least four aspects should be examined:

1. **CPU time:** amount of work needed to produce the result.
2. **Allocation rate:** number and total size of objects allocated.
3. **Garbage collection:** temporary objects increase garbage collection pressure.
4. **Retained memory:** excess reserve capacity or intermediate results still referenced.

Concatenating with `+` in a loop typically creates many intermediate Strings. They quickly become garbage after each iteration, yet still consume allocation bandwidth and can cause GC to run more frequently. A builder reduces intermediate accumulated strings, though it still needs a buffer, may expand, and creates the result String when `toString()` is called.

Therefore do not look at a single nanoseconds/op number alone. On large workloads, allocation bytes/op and GC rate can explain why latency rises under heavy load.

## 6. Measuring microbenchmarks with JMH

`JMH` (Java Microbenchmark Harness) is a benchmarking framework for the JVM. It manages warmup, measurement iterations, JVM forking, and result consumption to reduce biases commonly encountered when measuring manually.

Create benchmarks in a separate JMH project or use JMH's official archetype configuration. The project needs the `jmh-core` dependency and `jmh-generator-annprocess` annotation processor; do not merely add annotation imports to an ordinary Java project and expect benchmarks to run on their own.

The example below compares three concatenation approaches on the same data array:

```java
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.Mode;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
public class StringAccumulationBenchmark {

    @Param({"100", "1000", "10000"})
    public int count;

    private String[] parts;

    @Setup(Level.Trial)
    public void setup() {
        parts = new String[count];
        for (int i = 0; i < count; i++) {
            parts[i] = "record-" + i;
        }
    }

    @Benchmark
    public String plusInLoop() {
        String result = "";
        for (String part : parts) {
            result += part;
        }
        return result;
    }

    @Benchmark
    public String builderDefaultCapacity() {
        StringBuilder result = new StringBuilder();
        for (String part : parts) {
            result.append(part);
        }
        return result.toString();
    }

    @Benchmark
    public String builderEstimatedCapacity() {
        StringBuilder result = new StringBuilder(count * 12);
        for (String part : parts) {
            result.append(part);
        }
        return result.toString();
    }
}
```

In the example:

- `@State(Scope.Thread)` creates separate state per benchmark thread.
- `@Setup(Level.Trial)` creates inputs outside the measured section.
- `@Param` runs multiple input sizes to show trends as N grows.
- Each benchmark returns a String; JMH consumes the return value to prevent eliminating all work as dead code.
- All three methods process the same `parts` array and produce the same content.
- Capacity `count * 12` is an estimate suitable for `record-N` data in this parameter range; not a universal formula for all data.

To run, package the project per JMH configuration and use the JMH-generated benchmark runner. JMH's GC profiler, such as `-prof gc`, can be enabled to observe allocation rate and allocation bytes per operation. Record the JDK version, JMH version, CPU, operating system, heap, and GC configuration alongside results.

## 7. Reading benchmark results properly

There is no single fixed number valid for every machine. Read results by asking:

- As element count grows from 100 to 10,000, how does time scale?
- Does `plusInLoop` grow faster than builder?
- Does pre-sizing reduce time or allocation compared to the default builder?
- Is the difference large enough to matter in a real application?
- Do allocation bytes/op and GC explain latency differences?

For repeated concatenation, builder is expected to scale roughly linearly with total data; repeated `+` can grow faster due to processing prefixes repeatedly. Specific results still depend on JDK, string sizes, CPU, and GC. Do not conclude from a single run or a single N configuration.

If the estimated-capacity builder is faster than the default builder, it indicates buffer expansion has a cost in the measured workload. If the difference is tiny, summing lengths before appending may not be worth the added complexity.

## 8. Pitfalls when measuring manually with System.nanoTime()

A simple measurement snippet like this is insufficient to draw conclusions:

```java
long start = System.nanoTime();
String result = concatenateWithBuilder(parts);
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
```

`System.nanoTime()` is suitable for measuring elapsed time in applications, but a single call around a small operation is not a reliable microbenchmark. Factors causing bias:

- **JIT warmup:** the first run may include class loading, interpreter execution, and JIT compilation.
- **Dead-code elimination:** if the result is unused, the JVM may eliminate part of the work.
- **Constant folding/hoisting:** overly predictable data and computations may be optimized differently from real workloads.
- **GC:** one measurement may coincide with GC while another does not.
- **System noise:** other processes, CPU frequency, thermal throttling, and scheduler affect results.
- **Too few samples:** a single measurement cannot show variance or outliers.
- **Non-equivalent benchmarks:** one approach includes input creation while another measures only concatenation.

If you need to measure the duration of a real business operation in an application, `nanoTime()` is a reasonable tool for elapsed time. If you need to compare micro-performance between two implementations, use JMH and design the benchmark properly.

## 9. Benchmark design principles

| Principle | How to apply |
| --- | --- |
| Measure the same work | Same inputs, order, null rules, and output |
| Separate setup from measurement | Create input arrays in `@Setup` |
| Warmup | Let the JVM run enough iterations before taking measurements |
| Fork | Run multiple independent JVMs to reduce bias from previous JVM state |
| Use multiple sizes | Observe scaling trends, not just one N |
| Keep results observable | Return the result or use `Blackhole` |
| Measure allocations | Use an appropriate profiler, such as JMH `-prof gc` |
| Repeatable under control | Avoid running other heavy workloads concurrently |
| Record the environment | Record JDK, CPU, GC, heap, OS, and benchmark configuration |
| Verify correctness | Confirm outputs across approaches match before comparing |

Do not add an outer loop solely to lengthen measurement duration if JMH already measures an operation cleanly. Hand-crafted loops can be optimized differently by the JIT and obscure the cost of an actual single call.

## 10. Measuring in real applications using profiling

A microbenchmark answers a narrow question: how expensive is a snippet relatively under controlled conditions? It does not prove by itself that string concatenation is the bottleneck in the system.

When an application has latency or allocation issues:

1. Use metrics to identify affected endpoints or tasks.
2. Profile CPU and allocation under a representative workload.
3. Look for stack traces creating many Strings or character arrays.
4. Check temporary object counts and GC pause/allocation rates.
5. Change concatenation at hot spots backed by evidence.
6. Re-measure the same workload and verify output correctness.

`Java Flight Recorder` (JFR) is a profiling tool included in modern JDKs, useful for observing allocations, CPU, and GC in running applications. JFR is suited for finding where costs arise; JMH is suited for comparing small alternatives under controlled conditions.

Do not optimize a concatenation snippet just because it looks inelegant. If profiling shows time is mostly spent in I/O, database, or other processing, switching to a builder may not noticeably change overall latency.

## 11. Other options when joining collections of elements

If the goal is joining elements with a delimiter, specialized APIs can express intent better:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi");

String joined = String.join(", ", names);
// An, Binh, Chi
```

`String.join()` has existed since Java 8 and accepts `Iterable<? extends CharSequence>`. With a delimiter and prefix/suffix:

```java
StringJoiner joiner = new StringJoiner(", ", "[", "]");
joiner.add("An");
joiner.add("Binh");
joiner.add("Chi");

String result = joiner.toString();
// [An, Binh, Chi]
```

`StringJoiner` has also existed since Java 8. If each element needs to be transformed before joining in a Stream, `Collectors.joining()` is an option; weigh cost and clarity rather than using Stream simply because you can.

Joining APIs still have to create the final result String. The main difference is that they encapsulate delimiter rules and express intent, not that they eliminate all string concatenation costs.

## 12. When should you pre-size?

Pre-sizing is useful when:

- Element count or estimated total length is relatively stable.
- The result is large enough that multiple buffer expansions incur noticeable cost.
- The reserved size does not excessively increase retained memory.
- Benchmarks or profiling show pre-sizing yields measurable improvement.

Pre-sizing is not needed in every method. For a short string, the default constructor is usually simple enough. For very large outputs that can be estimated from input data, initial capacity can reduce expansions. If estimates are often wildly off, reconsider the calculation or keep the default builder.

Capacity is measured in UTF-16 code units, the same unit as `StringBuilder.length()`, not UTF-8 bytes and not user-visible graphemes.

## 13. Common mistakes

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Using `+=` to accumulate thousands of elements | Repeatedly creates result strings and processes prefixes | Use one `StringBuilder` outside the loop |
| Replacing every `+` with a builder | Makes short, fixed code verbose | Keep `+` for small, clear expressions |
| Assuming Java 9+ eliminates loop concatenation cost | Concat expression optimization does not turn loop accumulation into one shared builder | Use a builder for dynamic accumulation |
| Pre-sizing with an arbitrarily huge number | Retains unnecessary excess memory | Estimate from data or measure |
| Summing total length beforehand without accounting for pass cost | Estimation pass can cost more than the benefit | Compare default builder and pre-sized builder |
| Measuring only once with `nanoTime()` | Skewed by warmup, JIT, GC, and noise | Use JMH for microbenchmarks |
| Not consuming benchmark results | JVM may eliminate unobservable work | Return the result or use Blackhole |
| Creating inputs inside the benchmark method | Measures setup rather than just concatenation | Create inputs in `@Setup` |
| Comparing two algorithms with different outputs | Results are not equivalent | Verify identical output |
| Measuring time only, ignoring allocations | Misses GC pressure from temporary Strings | Use an allocation/GC profiler |
| Concluding from a single input size | Misses scaling complexity as N grows | Use multiple `@Param` values |
| Microbenchmark improves yet application does not speed up | The snippet may not be on the hot path | Profile real workloads before and after |

## 14. Practice exercises

### Exercise 1 — Complexity estimation

A loop concatenates N strings, each of average length M characters, using `result += part`. Why can the amount of prefix data processed scale as O(MN²)?

**Answer:** the k-th iteration creates a result of length approximately kM; the sum of prefix lengths across N iterations is M(1 + 2 + ... + N), equal to M·N(N+1)/2.

### Exercise 2 — Choosing a concatenation approach

A log line joins three fixed values: service name, request ID, and status. Is manually creating a `StringBuilder` necessary?

**Answer:** not necessarily. A short, fixed `+` expression is usually clear, and modern compilers/runtimes can optimize it.

### Exercise 3 — Accumulating in a loop

A batch has 5,000 elements and needs to concatenate all of them into one String. What implementation should you start with?

**Answer:** create one `StringBuilder` before the loop, append each element, and call `toString()` once after the loop.

### Exercise 4 — Pre-size

You already know the total length of elements from input metadata. How can that help?

**Answer:** pass the total length as initial capacity to reduce the number of builder expansions. Measure to confirm the benefit and weigh the cost of summing if an extra pass over data is required.

### Exercise 5 — JMH setup

Why should the `parts` array be created in `@Setup` instead of inside each benchmark method?

**Answer:** so measurement focuses on the concatenation approach, without unintentionally adding input-creation cost to one or all approaches.

### Exercise 6 — Dead-code elimination

A benchmark concatenates strings but discards the result without observing it. What is the risk?

**Answer:** the JVM can eliminate the work if the result does not affect observable behavior. Return the result from the benchmark or use `Blackhole` so JMH consumes it.

### Exercise 7 — Distinguishing JMH and profiling

JMH shows a builder is faster than `+` in a test. Does that prove string concatenation is the production bottleneck?

**Answer:** no. JMH compares code snippets under controlled conditions; real workload profiling is needed to determine whether concatenation lies on the hot path and noticeably impacts latency/allocation.

## Remember

- `result += part` in a loop typically creates a new accumulated string on every iteration; total prefix processed can grow as O(MN²).
- A single `StringBuilder` used across the loop usually reduces accumulation cost closer to proportional to total character count, plus buffer expansion and final result creation cost.
- Keep the `+` operator for short, fixed concatenation expressions; Java 9+ optimizes concat expressions via `invokedynamic`/`StringConcatFactory`, but that does not turn every `+=` loop into a single builder.
- Pre-size when a reasonable estimate exists and the benefit is measured; capacity uses UTF-16 code units.
- Measure identical inputs and outputs, separating setup, warmup, forking, and multiple data sizes; JMH helps control these factors.
- Use benchmark return values or `Blackhole` to avoid dead-code elimination; measure allocations/GC alongside time.
- `System.nanoTime()` is suitable for measuring elapsed time of real operations, not sufficient for single-run microbenchmarks.
- Use JFR/profiling to identify allocations and CPU in real applications; use JMH to compare small alternatives.
- For delimited joining, consider `String.join()`, `StringJoiner`, or `Collectors.joining()` when semantics fit.

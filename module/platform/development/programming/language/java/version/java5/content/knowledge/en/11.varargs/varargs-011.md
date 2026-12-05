# Allocation Overhead and When to Prefer Fixed-Arity Signatures

## 1. Why does varargs have overhead worth considering?

**Varargs (variable arity)**, introduced in Java 5, allows a method to accept a flexible number of arguments using the `Type...` syntax. It remains a practical feature in modern Java, especially for data-aggregation APIs, message formatting, and functions accepting variable-length lists of elements.

```java
static int sum(int... numbers) {
    int result = 0;
    for (int number : numbers) {
        result += number;
    }
    return result;
}

// Có thể gọi với 0, 1 hoặc nhiều đối số:
int a = sum();
int b = sum(10);
int c = sum(10, 20, 30);
```

The external syntax is concise, yet inside the method, `numbers` actually has type **`int[]`**. When a call passes separate arguments like `sum(10, 20, 30)`, Java creates an appropriate array to hold those arguments and passes the array into the method. This process can cause **memory allocation and extra work for the GC**, especially when the call sits on a very frequently executed path.

However, not every varargs call creates a new array at runtime: callers may already pass an existing array; the compiler/JIT can also optimize some cases. Actual performance depends on the call form, JDK optimizations, and how the method uses the array.

**Lesson goals:**

1. Understand the difference between an `int...` signature and calling with multiple separate arguments.
2. Recognize when an array is created for a varargs call and when an existing array is passed directly.
3. Analyze allocation costs, boxing, and impact on runtime/GC without making absolute generalizations.
4. Decide when to use **fixed-arity signatures**, **multiple overloads**, **varargs**, or **array/collection parameters** based on API needs.
5. Measure performance properly using JMH before optimizing hot paths.

## 2. Varargs is essentially an array parameter

In a method declaration, a `T...` parameter corresponds to a `T[]` array parameter. This parameter must stand **last** in the parameter list.

```java
static int sum(int... values) {
    System.out.println(values.length); // values là int[]
    int result = 0;
    for (int value : values) {
        result += value;
    }
    return result;
}
```

The main difference lies in **call syntax**: a function with a varargs parameter allows passing multiple separate elements. The following forms illustrate how the compiler handles it:

| Call | Language-level meaning | New array for varargs? |
| --- | --- | --- |
| `sum()` | Passes an empty `int[]` array when using variable arity | Semantically has an empty array; runtime optimization depends on JIT |
| `sum(5)` | Packs `5` into a one-element array | An array is formed per call semantics |
| `sum(5, 7)` | Packs `5, 7` into a two-element array | An array is formed per call semantics |
| `sum(new int[]{5, 7})` | Passes an explicitly created array | No extra varargs conversion array needed |
| `int[] data = {5, 7}; sum(data)` | Directly passes the existing `data` array | No need to create a new array to bundle arguments |

To visualize, the call:

```java
int total = sum(5, 7);
```

has semantics nearly equivalent to:

```java
int[] temporary = new int[] {5, 7};
int total = sum(temporary);
```

This is a **semantic explanatory model**, not a guarantee that the virtual machine must allocate a physical array object after JIT optimization. Using the `temporary` variable is only to let learners clearly see the argument-packing step.

Conversely, a method declared as:

```java
static int sumArray(int[] values) { /* ... */ return 0; }
```

does not accept the syntax `sumArray(5, 7)`; callers must supply an `int[]`. The two methods `sum(int...)` and `sumArray(int[])` have the same JVM-level parameter type if the method names match, so **you cannot declare both `sum(int...)` and `sum(int[])` in the same class** as two separate overloads.

### 2.1. A varargs call can go through two modes

Java checks a method call with **fixed arity** first, then **variable arity** mode if needed. With a method `sum(int... values)`, calling forms differ:

```java
int[] existing = {1, 2, 3};

sum(existing);   // Chấp nhận như lời gọi truyền 1 tham số int[].
sum(1, 2, 3);    // Variable arity: gom 3 int vào int[].
sum();           // Variable arity: mảng rỗng.
```

Do not apply a rule of thumb like "whenever `...` appears, a new array is always allocated". Implicit array allocation cost comes from **the calling style** and can be eliminated by the JIT in suitable situations.

### 2.2. Passed arrays can be modified

`T...` does not automatically copy an existing array; therefore the method can act directly on the array passed by the caller:

```java
static void overwriteFirst(int... values) {
    if (values.length > 0) {
        values[0] = 999;
    }
}

int[] numbers = {1, 2};
overwriteFirst(numbers);
System.out.println(numbers[0]); // 999
```

If the method does not need to modify data, treat the varargs array as **read-only by API convention**. If modification is needed without affecting the caller's array, copy explicitly:

```java
static int[] sortedCopy(int... values) {
    int[] copy = values.clone();
    java.util.Arrays.sort(copy);
    return copy;
}
```

This copy incurs its **own allocation cost**, which must not be confused with the cost of varargs argument packing at the caller. An API that preserves input data sometimes needs that cost to uphold its contract.

## 3. What does the overhead consist of?

### 3.1. Temporary argument array

When an array needs to be created, the JVM must have space for the array header and elements. The approximate size depends on:

- Element kind: `int[]` stores `int` values, `Object[]` stores references.
- Number of elements: more arguments typically require a larger array.
- JVM implementation details, alignment, and compressed references mechanisms.

Do not fix a specific byte count for "one varargs call" because object sizes and optimizations vary across environments. A zero-size array is still an array object under Java semantics, yet can be optimized by the JVM under specific conditions.

When arrays are genuinely allocated at a high rate, they increase allocation throughput and can increase garbage collection activity. This is often worth watching on **hot paths** such as processing every message, every event, or every record of a large batch.

### 3.2. Packing, boxing, and unboxing costs

Primitive varargs and reference varargs have different characteristics:

```java
static long sumPrimitive(int... values) {
    long total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}

static int countObjects(Object... values) {
    return values.length;
}
```

```java
long total = sumPrimitive(10, 20, 30); // Mảng int[].
int count = countObjects(10, 20, 30);  // Mảng Object[]; int được boxing.
```

In `countObjects(10, 20, 30)`, the `int` arguments are converted to `Integer` to be placed in `Object[]`. **Boxing** may create additional objects or go through wrapper caching mechanisms; the JIT may also optimize it. Therefore, if an API only processes a specific numeric type, `int...` or `long...` has the advantage of avoiding the boxing that `Object...` requires here.

Do not infer that varargs is always the cause of boxing: `sumPrimitive(10, 20, 30)` creates an `int[]` array semantically, **without boxing each element**.

### 3.3. Method execution and data processing costs

Besides array allocation, performance also depends on whether the method:

- Iterates over how many array elements.
- Performs formatting/parsing, string allocations, I/O access, or synchronization locks.
- Gets inlined by the JIT or not.
- Retains the array after the call, returns the array outside, or stores it in another object.

If the method performs I/O or heavy processing, the cost of a short array may be negligible compared to the total work. For a simple method called millions of times, array-packing cost can become noticeable if the JIT fails to eliminate it.

**Accurate technical conclusion:** varargs **carries a risk** of causing array allocation for variable-arity calls; you cannot claim from source code alone that **every call definitely creates a heap allocation at runtime**.

## 4. JIT, escape analysis, and limits of automatic optimization

Modern JVMs can inline methods and use analyses such as **escape analysis** to determine whether a temporary array can be eliminated or replaced with direct operations on component values.

Example:

```java
static int sum(int... xs) {
    int result = 0;
    for (int x : xs) {
        result += x;
    }
    return result;
}

static int calculate(int a, int b) {
    return sum(a, b);
}
```

If `calculate` and `sum` are inlined and the optimizer proves the array does not need to exist as an external object, creating `int[]` at runtime **can** be eliminated. Yet this possibility depends on:

- JVM version and configuration, warm-up time, compilation thresholds.
- Whether the actual code gets inlined.
- Whether the array escapes scope, e.g., is returned, stored in a field, or passed to code the optimizer cannot analyze.
- Branching structure, virtual calls, method size, and workload characteristics.

Example where the array may have to exist at runtime:

```java
static int[] keep(int... values) {
    return values; // Trả tham chiếu mảng ra bên ngoài.
}

int[] saved = keep(1, 2, 3);
System.out.println(saved.length); // 3
```

In this example, calling code needs to observe the array object after the call; completely eliminating the object will be harder or incompatible with execution. Do not write an API that forces retaining the array just to have varargs syntax if the sole goal is reducing allocations.

Do not rely on a single optimization assumption to decide an API. Internal optimizations are not language-specification guarantees and can vary by runtime environment. Measuring on the target JDK, configuration, and workload establishes the real benefit of fixed-arity signatures.

## 5. What does a fixed-arity signature eliminate?

A **fixed-arity signature** is a method with a fixed number of parameters:

```java
static int sumTwo(int a, int b) {
    return a + b;
}
```

The call:

```java
int value = sumTwo(10, 20);
```

passes two `int` values directly without the step of packing them into a varargs array. The method still has other costs related to arithmetic, function calls, or allocations if its body creates objects; a fixed-arity signature only **avoids the argument-packing array from varargs**.

Comparison:

```java
static int add(int a, int b) {
    return a + b;
}

static int addAll(int... values) {
    int sum = 0;
    for (int value : values) {
        sum += value;
    }
    return sum;
}
```

```java
int x = add(3, 4);    // Chữ ký cố định.
int y = addAll(3, 4); // Chế độ varargs, có mảng ngầm theo ngữ nghĩa.
```

Both results are `7`, yet the contracts differ: `add` clearly states the task is **adding exactly two numbers**, while `addAll` allows **0 to many numbers**. Choosing the right signature is first about choosing the API contract; performance is a secondary factor when backed by measurement data.

### 5.1. When is a fixed-arity signature beneficial?

Prefer a fixed-arity signature when:

1. **The number of arguments is always fixed by business logic**, e.g., `distance(x1, y1, x2, y2)`, `clamp(value, min, max)`.
2. **The method is very short and called extremely frequently**, especially in computation loops or low-latency paths, where argument-dispatch cost is visible in benchmarks.
3. **Each parameter has a different meaning**, e.g., `openConnection(host, port, timeout)`: an `Object...` array loses parameter names/types.
4. **Each parameter's type must be explicit**, allowing the compiler to catch errors instead of merely checking generic argument counts.
5. **You do not want callers to pass 0 or arbitrarily many elements**, because those counts are invalid under the contract.

In the cases above, varargs can make the API less clear even before discussing performance.

### 5.2. Do not replace varargs with too many fixed parameters out of fear of arrays

For example, `formatMessage(String template, Object... args)` describes an argument set of naturally variable length. Creating methods `formatMessage(template, arg1, ..., arg20)` usually bloats the API and maintenance cost, while string formatting itself likely costs far more than packing an array.

Evaluate call frequency, hot paths, data sizes, and measurement results. **Allocation optimization is only worth doing when preserving a clear contract and delivering observable gains.**

## 6. Fixed-arity overloads combined with varargs

If most calls use a small stable number of arguments yet occasionally need more, you can provide **fixed-arity overloads for common cases** and a varargs overload as fallback:

```java
public final class Scores {
    private Scores() {}

    public static int total(int a) {
        return a;
    }

    public static int total(int a, int b) {
        return a + b;
    }

    public static int total(int... values) {
        int result = 0;
        for (int value : values) {
            result += value;
        }
        return result;
    }
}
```

```java
System.out.println(Scores.total(10));          // 10: overload cố định.
System.out.println(Scores.total(10, 20));      // 30: overload cố định.
System.out.println(Scores.total());            // 0: overload varargs.
System.out.println(Scores.total(10, 20, 30));  // 60: overload varargs.
```

By overload resolution rules, Java prioritizes methods applicable via **fixed-arity** calls before considering **variable arity**. Hence `total(10, 20)` uses the `total(int, int)` version, while `total(10, 20, 30)` uses varargs.

**Key performance decision point:** a fixed-arity overload must have an implementation that actually processes parameters directly. If a fixed-arity overload simply creates an array and delegates to varargs:

```java
static int totalTwo(int a, int b) {
    return Scores.total(new int[] {a, b});
}
```

then an array is still explicitly created (though JIT might optimize it). The goal of reducing argument-packing allocations has not been achieved at the source-code level. Choosing overloads only makes sense when the implementation code and actual call counts fit.

Modern Java also uses this design combining fixed-arity overloads and varargs. For instance, `List.of` has overloads for common element counts and a varargs form for accepting more elements. This is a good example of balancing **API usability** with implementation optimization opportunities; do not infer its runtime behavior without measuring.

### 6.1. Beware of ambiguous overloads

Varargs participates in overload resolution alongside fixed-arity methods. Some designs can cause compile-time errors because there is no clear choice:

```java
static void record(int... codes) { }
static void record(String... labels) { }

// record(); // Lỗi biên dịch: cả hai varargs đều nhận 0 đối số,
//           // không có phương thức cụ thể hơn.
```

If an API needs a zero-argument call, define its specific meaning or avoid varargs overloads that can overlap. In public APIs, reliable compilation and understandability usually matter more than trying to save a small array.

## 7. When to use varargs, arrays, or collections?

| Actual need | Suggested signature | Reason |
| --- | --- | --- |
| Always exactly two coordinates | `distance(double x, double y)` | Fixed meaning and parameter count |
| Always exactly one pair of values | `combine(int a, int b)` | No need to create an argument array |
| Accept 0 to many small elements, convenient call syntax | `sum(int... values)` | Varargs makes the API easy to use |
| Accept an existing array in data-processing code | `process(int[] values)` or `process(int... values)` called with an array | Can pass an existing array without extra packing |
| Accept a dataset with lifecycle and many collection operations | `process(Collection<Item> items)` | Expresses data as a collection, provides collection APIs |
| High-performance operations on primitive data | `process(int[] values)` or `process(int... values)` depending on call style | Avoids boxing when needed |
| Argument count usually 1–2 but occasionally more | Fixed overloads + fallback varargs | Optimizes common cases while staying flexible |
| Each parameter has a distinct role | `connect(host, port, timeout)` | Preserves meaning, type safety, and avoids ambiguity |

`Collection<T>` or `List<T>` makes sense when callers already hold data in collection form. Do not assume switching from varargs to `List<T>` always allocates less: creating `List.of(a, b, c)` at the caller can also allocate objects, and collections have different properties from arrays. Examine the entire data flow, not just a single signature.

When using reusable arrays to reduce allocations, remember the API can observe or mutate array contents. Clear contracts for ownership, mutability, concurrency, and lifecycle are needed; do not share a mutable array across threads merely to reduce allocations.

## 8. Two common application scenarios

### 8.1. Logging repeatedly within a request

Suppose a formatting function uses varargs:

```java
static String render(String pattern, Object... args) {
    return String.format(java.util.Locale.ROOT, pattern, args);
}
```

With the call `render("order=%d", orderId)`, the primitive `orderId` argument is boxed to be placed into `Object[]`; inside `String.format`, much other work also happens. If called frequently, measure to see which part dominates cost.

When a logging framework provides fixed-arity and varargs overloads, use the API per the framework's contract. For logs that can be disabled by level, avoid eagerly computing expensive objects/strings when the log will be skipped:

```java
// Minh họa nguyên tắc, tên API phụ thuộc thư viện logging.
//
// if (logger.isDebugEnabled()) {
//     logger.debug("result={}", expensiveDescription());
// }
```

Checking the log level helps avoid **expensive argument evaluation** when unnecessary. It is not proof that varargs always allocates or that every framework forces users to check log levels manually; many modern logging APIs have their own deferred/lazy mechanisms. Consult the specific logger's specification.

### 8.2. Computing inside a large data loop

Suppose each record only needs the sum of two numbers:

```java
static int score(int base, int bonus) {
    return base + bonus;
}

static int scoreMany(int... values) {
    int sum = 0;
    for (int x : values) {
        sum += x;
    }
    return sum;
}

static int process(int[] bases, int[] bonuses) {
    int sum = 0;
    for (int i = 0; i < bases.length; i++) {
        sum += score(bases[i], bonuses[i]);
    }
    return sum;
}
```

The signature `score(int, int)` clearly describes the "exactly two numbers" contract, with no array packing needed. If replaced with `scoreMany(bases[i], bonuses[i])`, the source code has an array-packing operation on every iteration. The JIT might optimize that array away; to know whether this affects application latency or GC, measure it.

If business logic genuinely requires a flexible number of elements, varargs can still be a good choice. Do not alter API semantics merely because a synthetic benchmark example shows a small difference.

## 9. Measure properly before deciding to optimize

### 9.1. Why using `System.nanoTime()` in a loop is not enough

Microbenchmarks on the JVM can be skewed by:

- The JIT not yet warmed up and optimizing after several runs.
- Inlining, constant folding, dead code elimination, or escape analysis.
- GC, heap resizing, OS scheduling, and background load.
- Measurement code not resembling real data or branches.
- Constant arguments and unconsumed results causing computations to be optimized away.

Do not conclude "varargs is N times slower" from a simple hand-written measurement. **JMH (Java Microbenchmark Harness)** provides warm-up, forking, and measurement mechanisms to reduce common biases.

### 9.2. Benchmark template that can be placed in a JMH project

The following snippet is a **measurement exercise template**. It does not run during authoring of this content; learners can place it in a project configured with JMH (library `org.openjdk.jmh`):

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class VarargsCostBenchmark {
    private int a = 17;
    private int b = 23;

    static int fixed(int x, int y) {
        return x + y;
    }

    static int variable(int... values) {
        int sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public int fixedCall() {
        return fixed(a, b);
    }

    @Benchmark
    public int varargsCall() {
        return variable(a, b);
    }
}
```

Using data from state and **returning results to JMH** helps avoid some cases where the compiler eliminates computations. Run across multiple forks with warm-up per JMH guidelines. You can use an allocation profiler, such as `-prof gc`, to observe `gc.alloc.rate.norm` (bytes allocated per operation) and GC metrics.

When interpreting results:

1. If `varargsCall` has near-zero allocation, the JIT may have eliminated the temporary array in this workload; that is **not** a guarantee for every call site.
2. If allocation occurs, check whether the method was prevented from inlining or whether data escaped.
3. Compare throughput/latency alongside allocation metrics; lower allocation does not automatically mean faster in every case.
4. Test with varying argument sizes and real JDKs/configurations.
5. Before making public API changes, also run **application-level benchmarks** to see if the benefit is significant.

Do not use hypothetical benchmarks as proof that every JDK always allocates varargs arrays or that every fixed-arity overload is always faster.

## 10. Common design mistakes and misconceptions

| Claim | Reality |
| --- | --- |
| "Every varargs call definitely creates an array on the heap." | Under variable arity an array exists semantically, yet the JIT can optimize allocation away. |
| "Passing an existing array to varargs still packs it into another array." | `sum(existingIntArray)` passes a matching array directly; no extra argument-packing array is needed. |
| "Varargs automatically copies the input array so mutating is safe." | When passing an existing array, the callee receives a reference to that array. |
| "`int...` always boxes each element." | `int...` uses `int[]`; boxing occurs in cases such as passing `int` to `Object...`. |
| "Changing `int...` to `int[]` makes the JVM immediately faster." | Same array parameter type; impact depends on **how callers pass data**, not just how the signature is written. |
| "A fixed-arity overload always avoids allocation even if it delegates to varargs." | If the overload creates an array itself, the cost may still exist at runtime. |
| "Varargs should not be used in production code." | Varargs remains appropriate for APIs accepting a flexible element count and on non-allocation-sensitive paths. |
| "A quick benchmark with `nanoTime` is enough." | Must account for warm-up, JIT, GC, dead-code elimination, and realistic data. |
| "Switching to `List` always reduces allocations." | Collection creation and boxing costs can appear at the caller; the full data path must be measured. |

### Language trap: a single `null` value can be interpreted as a `null` array

With the method:

```java
static void printAll(String... items) {
    System.out.println(items == null ? "array is null" : items.length);
}
```

Two calls have different meanings:

```java
printAll((String[]) null); // Truyền chính mảng null.
printAll((String) null);   // Mảng một phần tử, phần tử đó là null.
```

The call `printAll(null)` can be interpreted in fixed-arity mode as passing a `null` `String[]` and usually triggers a compiler warning about potential confusion. If you want "one element that is null", explicitly cast `(String) null`; if you want "a null array", cast `(String[]) null`. This ambiguity is an additional reason to consider a fixed-arity signature when parameter sets have clear business meaning.

## 11. Decision guide by scenario

When reviewing a varargs signature, ask yourself in sequence:

1. **Does the number of values truly vary?** If it is always 2 or 3 elements with clear roles, use a fixed-arity signature.
2. **Does the caller already have an array or collection?** If so, consider accepting that data form directly to avoid creating objects solely to call the function.
3. **Is the method on a hot path?** If not, prioritize API clarity. If yes, benchmark allocation and latency.
4. **Are the arguments primitive types?** Avoid switching to `Object...` unnecessarily because boxing and type checks can add cost.
5. **Does the array need to be retained/modified?** Define ownership and copy when needed to prevent unintended side effects.
6. **Can fixed-arity overloads and varargs be combined?** Only do so if common cases genuinely benefit and no ambiguity is introduced.
7. **Has the array-creation cost already been eliminated by the JIT?** Use measured data instead of guesswork.
8. **Is the API easy to use and hard to misuse?** Do not trade clarity to save an unverified cost.

Pragmatic rule: **choose a fixed-arity signature when argument count and roles are fixed; choose varargs when flexible element count is intrinsic to the API; only optimize allocations after identifying hot paths and measuring gains**.

## 12. Self-assessment exercises

Consider the program:

```java
public final class VarargsReview {
    static int add(int a, int b) {
        return a + b;
    }

    static int sum(int... values) {
        int result = 0;
        for (int value : values) {
            result += value;
        }
        return result;
    }

    public static void main(String[] args) {
        int[] data = {2, 3, 4};

        System.out.println(add(2, 3)); // A
        System.out.println(sum(2, 3)); // B
        System.out.println(sum(data)); // C
        System.out.println(sum());     // D
    }
}
```

Answer:

1. What values do A, B, C, and D print?
2. Which calls require packing separate arguments into an array under varargs semantics?
3. If `sum` modifies `values[0]` when the array is non-empty, which call can modify `data` in `main`?
4. If millions of records all need to add exactly two numbers, which signature describes this better? Can you assert for sure how much faster that signature runs?
5. When calling `sum(1, 2, 3)`, does boxing occur?
6. Why can't `sum(int...)` and `sum(int[])` coexist as two overloads in one class?
7. If you write a fixed-arity overload that internally calls `sum(new int[]{a, b})`, is zero allocation guaranteed?

**Reference answers:**

1. A = `5`, B = `5`, C = `9`, D = `0`.
2. B and D have an argument-packing array under variable-arity semantics; C passes an existing array; A is a fixed-arity signature. Even with D being an empty array, one still cannot assert that actual runtime allocation definitely occurs after JIT.
3. C: `data` is passed directly into `sum`.
4. `add(int, int)` is clear and needs no array-packing step; runtime differences must be measured on the real system.
5. No: `int...` is `int[]`; boxing occurs when using a corresponding reference type, such as `Object...`.
6. Because `int...` is an `int[]` array parameter in the method signature; declaring both duplicates the signature.
7. No. The array is still explicitly created in source code; the JIT may eliminate it in some cases, yet it is not guaranteed.

## 13. References

- [Java Language Specification `8.4.1 — Formal Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1): syntax and nature of variable-arity parameters.
- [Java Language Specification `15.12.2 — Compile-Time Step 2: Determine Method Signature](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2): overload resolution, fixed-arity and variable-arity phases.
- [Java Language Specification `15.12.4.2 — Evaluate Arguments](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.4.2): array creation for variable-arity calls in Java semantics.
- [OpenJDK JMH](https://github.com/openjdk/jmh): standard toolkit for building Java microbenchmarks, guiding warm-up, forking, and profilers.
- [Java SE 25 API — `List.of`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#of()): illustrates an API having fixed-arity overloads and a variable-arity overload.

**Key takeaway:** The most important cost to recognize is **the temporary argument-packing array in varargs calls with separate elements**; it may be accompanied by boxing in certain reference-type signatures. Passing an existing array needs no extra packing step. The JIT can eliminate allocations, yet this is an implementation optimization, not a Java guarantee. Choose fixed-arity signatures when the problem has stable parameter counts and specific meanings, and use benchmarks to determine remaining costs on the real system.

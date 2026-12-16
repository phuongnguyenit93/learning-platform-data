# Boxing, Unboxing, and Allocation Impact

## Learning Objectives

After this lesson, you will be able to:

- Explain the difference between **primitive types** and **wrapper types** in Java, especially **int** and **Integer**.
- Identify where **boxing**, **unboxing**, and implicit conversions occur in assignments, arithmetic, collections, generics, streams, and lambdas.
- Recognize common correctness bugs: **NullPointerException** on unboxing, identity-vs-value **`==`** comparison mistakes, and integer overflow.
- Distinguish **language-level boxing operations** from **actual objects allocated on the heap**; understand wrapper caching and JIT optimizations such as escape analysis.
- Compare **int[]**, **Integer[]**, **List<Integer>**, and **IntStream** in terms of data representation, nullability, storage overhead, and access patterns.
- Design hot data using primitive arrays or SoA columns when processing large sets while keeping IDs, contracts, and correctness checks intact.
- Propose valid measurements of **allocation rate, GC, throughput, and latency** before concluding a change improves performance.

This lesson belongs to the **Java and JVM** chapter of **DATA_ORIENTED_PROGRAMMING**. The module emphasizes data-centric design: expressing clear data contracts, reducing hard-to-control mutable state, separating processing from data models, and then evaluating memory layout, locality, ECS, batching, and SIMD. Boxing/unboxing is a key link because the data types we choose can turn a simple numeric operation into extensive object and reference traversal.

## 1. Primitives and Wrappers: Numeric Values Are Not Always Represented the Same Way

Java has primitive types such as **boolean, byte, short, char, int, long, float, double**. Each has a corresponding wrapper class, such as **Boolean, Byte, Short, Character, Integer, Long, Float, Double**.

~~~java
int score = 85;             // Primitive value.
Integer wrappedScore = 85;  // Integer is a reference to a wrapper object.

int next = score + 5;
int nextWrapped = wrappedScore + 5;
~~~

Both additions return the same value, yet their underlying data and conversions differ:

| Property | **int** | **Integer** |
|---|---|---|
| Nature | Primitive value | Reference to a wrapper object |
| Null value | Impossible | Possible |
| Array storage | **int[]** holds primitive values | **Integer[]** holds references |
| Generic **List<T>** usage | Cannot use **List<int>** directly | Uses **List<Integer>** |
| Has object methods | No | Yes, e.g., **intValue()**, **compareTo()** |
| **`==`** comparison between two same-type variables | Compares numeric values | Compares reference identity |
| Wrapper allocation risk | No wrapper needed to represent int | May require object allocation, depending on caching and optimization |
| Null unboxing risk | No | Yes |

Note: a local primitive variable does not strictly have to live on the stack, and a value can reside in a CPU register. The JVM/JIT is free to optimize storage as long as program semantics are preserved. Therefore, never memorize an absolute rule like "primitives always live on the stack, wrappers always live on the heap" as an exact execution model.

### 1.1. When Are Wrappers Needed?

Wrappers have legitimate roles:

- As elements of **List<Integer>**, **Set<Long>**, or keys/values in generic **Map**s.
- Representing **nullable/optional** states with `null` when permitted by the contract.
- Interoperating with reference-based APIs, reflection, frameworks, or ORM models.
- Using utilities like **Integer.parseInt**, **Integer.compare**, and type constants.

The goal is not to eliminate all wrappers. The goal is **to avoid allocating or retaining unnecessary wrappers on hot large-scale numeric paths**.

## 2. What Are Boxing and Unboxing?

**Boxing** converts a primitive value into its corresponding wrapper representation. **Unboxing** extracts the primitive value from a wrapper.

~~~java
int raw = 42;

Integer boxed = raw;    // Autoboxing.
int restored = boxed;   // Auto-unboxing.

Integer explicitBox = Integer.valueOf(raw);
int explicitValue = explicitBox.intValue();
~~~

In Java, **autoboxing/unboxing** is inserted automatically based on the type context of assignments or expressions. For **int** and **Integer**, the conceptual mental model is:

~~~text
Integer boxed = raw;
    ~ Integer.valueOf(raw)

int restored = boxed;
    ~ boxed.intValue()
~~~

The **~** symbol indicates an illustrative equivalence, not Java syntax. Actual bytecode or JIT-generated machine code may differ after optimization.

### 2.1. Contexts That Commonly Trigger Boxing

~~~java
int n = 1234;

Integer a = n;                 // Assigned to Integer.
Object b = n;                  // Boxes int, then widens reference.
java.util.List<Integer> list = new java.util.ArrayList<>();
list.add(n);                   // List<Integer>.add requires Integer.
~~~

**List<Integer>** cannot store raw `int` values directly under Java's generics model. Calling **add(n)** triggers boxing semantics to create or obtain a suitable `Integer` reference.

### 2.2. Contexts That Commonly Trigger Unboxing

~~~java
Integer count = 10;

int next = count + 1;           // Needs int for addition.
long widened = count;           // Unboxes then widens int to long.
boolean enough = count > 5;     // Unboxes to compare against int.
~~~

In **count + 1**, Java performs arithmetic on primitive values. If the result is stored back into an `Integer` variable, boxing occurs again:

~~~java
Integer count = 10;
count++;  // Unbox -> int arithmetic -> box back.
~~~

This does **not** make **count++** an atomic operation. If multiple threads mutate a shared `Integer` variable without synchronization, lost updates or data races can occur.

### 2.3. Loops Can Unbox Many Times

~~~java
static long sumBoxed(java.util.List<Integer> values) {
    long total = 0;
    for (Integer value : values) {
        total += value;  // Unboxes on every element.
    }
    return total;
}
~~~

This method does not necessarily **allocate a new wrapper on each iteration**; wrappers may already exist from building the list. Still, the loop must load references, extract each `Integer`'s value, and enforce a policy for `null` elements.

## 3. Correctness Trap: Unboxing Null

A wrapper can hold a `null` reference, whereas a primitive cannot.

~~~java
Integer score = null;
int raw = score;  // Throws NullPointerException.
~~~

This is not a compile-time error. Java allows unboxing conversion wherever a primitive is expected; the failure surfaces at runtime if the reference is `null`.

### 3.1. An Easily Overlooked Scenario

~~~java
java.util.Map<String, Integer> scores =
    new java.util.HashMap<>();

int current = scores.get("student-99");
~~~

If the map lacks the key, **get** returns `null`. Assigning it to `int` unboxes `null` and throws **NullPointerException**.

When the contract defines a missing key as `0`:

~~~java
int current = scores.getOrDefault("student-99", 0);
~~~

However, **getOrDefault** only works when **0 is truly a valid default**. If the map can contain keys explicitly mapped to `null`, **getOrDefault** does not replace that stored `null` with `0`; unboxing can still fail.

If you must distinguish **no record** from **a value of 0**, use a different contract:

~~~java
Integer maybe = scores.get("student-99");
if (maybe == null) {
    // Handle missing record.
} else {
    int score = maybe.intValue();
    // Process score.
}
~~~

In maps permitting null values, **get() == null** can mean either "key absent" or "key mapped to null." To distinguish them accurately, check **containsKey** or disallow null values by policy.

### 3.2. Unboxing Can Hide in `if` Statements and Ternary Expressions

~~~java
Integer maybeLimit = null;

// if (maybeLimit > 0) { ... }  // NPE if executed.

if (maybeLimit != null && maybeLimit > 0) {
    System.out.println("Has positive limit");
}
~~~

The **&&** operator evaluates left-to-right and short-circuits: when **maybeLimit != null** is false, the right-hand side is not evaluated.

When mixing wrappers and primitives in **?:** conditional expressions, Java can also trigger unboxing due to type inference rules. Inspect the types of both branches carefully instead of assuming "one branch is `Integer`, so it is null-safe."

### 3.3. Never Use `try/catch` as a Contract for Missing Data

Catching `NullPointerException` is possible, yet for business data it usually masks missing state that should be modeled explicitly. Better practice:

1. Specify what `null` means.
2. Validate at the data ingestion boundary.
3. Convert into an appropriate internal representation.
4. Let hot loops operate on data whose invariants already hold.

## 4. Second Trap: `==` Compares `Integer` References

When comparing two `int` values with **==**, Java compares numeric values. When both operands are `Integer` references, **==** checks whether they refer to the same object.

~~~java
int x = 1_000;
int y = 1_000;
System.out.println(x == y);  // true.

Integer a = Integer.valueOf(1_000);
Integer b = Integer.valueOf(1_000);
// a == b checks reference identity, not value equality.
System.out.println(a.equals(b));  // true.
~~~

Never build logic relying on **a == b** for two wrappers created or obtained independently.

### 4.1. Why Small-Number Tests Can Mislead

**Integer.valueOf** caches a range of small values—in JDK 17 guaranteed to cover at least **-128 to 127**. Thus, boxing the same small integer twice can return the exact same reference:

~~~java
Integer a = Integer.valueOf(42);
Integer b = Integer.valueOf(42);

System.out.println(a == b);      // true in this scenario.
System.out.println(a.equals(b));  // true.
~~~

Outside the guaranteed cache range, behavior varies by JVM and configuration. **Never use `==` to compare wrapper values even when small tests return `true`.**

### 4.2. Comparing Correctly According to Contract

If guaranteed non-null:

~~~java
boolean equalValues = a.intValue() == b.intValue();
~~~

If nullable and null-null is considered equal:

~~~java
boolean equalNullable = java.util.Objects.equals(a, b);
~~~

If numeric ordering is needed:

~~~java
int order = Integer.compare(a.intValue(), b.intValue());
~~~

Choose the comparison based on **null semantics**, not merely the shortest syntax.

### 4.3. Wrappers Are Value-Based Objects

In modern JDKs, wrappers like `Integer` are considered value-based classes. Never rely on **object identity** or synchronization locks on wrappers as part of your business model.

For example, **synchronized(integerValue)** is not a valid way to lock a resource by numeric ID: the same numeric value may or may not resolve to the same wrapper instance under different conditions. Use dedicated lock objects or properly scoped synchronization mechanisms.

## 5. Does Every Boxing Operation Allocate a New Object?

**No.** This is the single most important nuance when evaluating performance.

A boxing expression can be executed by:

1. **Reusing a cached wrapper** for values within a supported cache range.
2. **Allocating a new wrapper** when an instance does not yet exist.
3. Being **optimized away by the JIT** to reduce or eliminate allocation when the object never needs to be observably materialized.

You cannot determine exact allocation counts simply by counting **Integer.valueOf** calls or autoboxing sites in source code.

### 5.1. `Integer` Cache

~~~java
Integer small1 = Integer.valueOf(12);
Integer small2 = Integer.valueOf(12);

Integer large1 = Integer.valueOf(123_456);
Integer large2 = Integer.valueOf(123_456);
~~~

For **12**, JDK 17's `Integer` cache applies. For **123_456**, do not rely on any general guarantee that the same wrapper instance will be reused.

On some JVMs, the cache range can be expanded via configuration. That does not change the design rule: **wrappers carry values, not reliable object identity**.

### 5.2. Escape Analysis

The JVM can use **escape analysis** to determine whether an object escapes the compiler's analysis scope. When suitable, the JIT compiler can:

- Eliminate allocations of objects that do not need to exist.
- Replace the object with individual field values (**scalar replacement**).
- Optimize away intermediate boxing/unboxing steps.

Example:

~~~java
static int increment(int value) {
    Integer box = Integer.valueOf(value);
    return box.intValue() + 1;
}
~~~

Semantically, there is boxing and unboxing. However, an optimizing JIT can prove the wrapper never escapes and keep the arithmetic in primitives.

**Never treat this optimization as a Java Language Specification guarantee.** It depends on the JVM, method hotness, call sites, and specific optimization conditions. There are cases where the JIT cannot eliminate the allocation.

### 5.3. When Wrappers Must Survive in Long-Lived Data

~~~java
java.util.List<Integer> values = new java.util.ArrayList<>();
for (int i = 1_000; i < 11_000; i++) {
    values.add(i);
}
~~~

The list retains `Integer` references so callers can read them later. Values outside the guaranteed cache range typically produce wrapper instances whose lifetimes outlive the local loop.

In this situation, you cannot expect the JIT to eliminate all wrappers like non-escaping temporaries. Retained memory and GC work can become substantial for huge lists, though exact impact depends on runtime, caching, and construction patterns.

### 5.4. Fast Allocation Does Not Mean Free

Many JVMs allocate small objects very rapidly using thread-local allocation buffers. Still, when many real wrappers are allocated and live long enough, costs remain:

- Per-object memory footprint and metadata overhead.
- References from collections to wrappers.
- Loading data across scattered memory locations.
- Tracking live objects and garbage collector work.
- Keeping a larger working set in CPU caches.

On the other hand, occasional boxing on cold paths is rarely worth trading away clear APIs. The objective is to **reduce genuinely prominent costs**, not ban every object everywhere.

## 6. Comparing Representations: `int[]`, `Integer[]`, and `List<Integer>`

### 6.1. Primitive Array

~~~java
int[] scores = {70, 85, 90, 100};
~~~

An **int[]** array holds contiguous `int` values in the array data region. Each `int` has a logical width of **32 bits = 4 bytes**. The array itself is still a Java object with a header and alignment; "no per-element wrapper" does **not** mean "zero allocation."

~~~text
int[]:

  array header | 70 | 85 | 90 | 100 |
                 4B   4B   4B    4B
~~~

When a loop merely computes a sum, it scans numeric data without dereferencing per-element pointers.

### 6.2. Wrapper Array

~~~java
Integer[] scores = {70, 85, 90, 100};
~~~

An **Integer[]** array holds **references**, not inline `int` fields embedded in each slot.

~~~text
Integer[]:

  array header | ref0 | ref1 | ref2 | ref3 |
                  |      |      |      |
                  v      v      v      v
                [70]   [85]   [90]   [100]
                Integer objects (may be cached/reused)
~~~

This diagram illustrates the reference model. Never assume every `ref` always points to a distinct object: several references may point to the same cached wrapper or retained instance.

### 6.3. `List<Integer>`

~~~java
java.util.List<Integer> scores = new java.util.ArrayList<>();
scores.add(70);
scores.add(85);
scores.add(90);
scores.add(100);
~~~

**ArrayList<Integer>** typically manages a reference backing array with **size and capacity**. Adding an `int` boxes it to satisfy the `Integer` reference type.

Strengths of `List`: convenient collection APIs, dynamic add/remove, and integration with generics and libraries. Weaknesses can include extra indirection and inability to perform pure primitive array scans like `int[]`.

### 6.4. Contract-Level Comparison

| Option | Element Data | Nullable? | Mid-Collection Add/Remove | Large Numeric Scans |
|---|---|---|---|---|
| **int[]** | Contiguous `int` values | No | Usually requires new array or manual capacity management | Often a strong candidate to test |
| **Integer[]** | References to `Integer` | Yes | Fixed-length array | Adds indirection and unboxing |
| **ArrayList<Integer>** | Reference array, external wrappers | Yes | Convenient dynamic API | Higher memory and scattered access risk |
| **IntStream** | Pipeline specialized for `int` | No null `int` elements | Not a storage collection | Avoids per-element boxing in pipeline |
| **List<ScoreRecord>** with **record ScoreRecord(int value)** | References to records holding `int` | List can hold null records | Clear domain API | Still traverses record objects |

A **record** with an `int` field avoids wrappers **for that field**, yet a list of records still stores references to record objects. Records do not automatically transform an object graph into contiguous SoA arrays.

## 7. Illustrative Memory Estimate for One Million Values

Suppose we store **N = 1,000,000** integer scores, mostly distinct and outside the small `Integer` cache range.

With **int[]**:

\[
\text{integer payload}\approx N\times 4
=4{,}000{,}000\text{ bytes}\approx 4\text{ MB}.
\]

Array header, alignment, and metadata still apply; the calculation above counts only payload.

With a collection referencing wrappers, the memory model adds:

\[
\text{references}
+\text{Integer objects}
+\text{container overhead}.
\]

As an illustration, **if** each reference slot takes roughly 4–8 bytes depending on JVM/configuration and each long-lived wrapper takes a few dozen bytes after header/alignment, total memory can be much larger than a primitive array.

**Do not treat these figures as empirical measurements.** Actual object footprint depends on:

- 32/64-bit JVM architecture and compressed reference settings.
- Object headers, class pointers, and alignment.
- Unused spare capacity in `ArrayList`.
- Wrapper caching, duplicate values, and reference sharing.
- JVM, GC, and data-construction optimizations.

To measure real footprint, profile on the **target JDK, CPU, JVM flags, and dataset**. Layout tools (such as JOL) help inspect object sizes; profilers or Java Flight Recorder show allocations and GC. This lesson does not assume a single JVM configuration across all machines.

### 7.1. Cache and Access Costs

~~~text
int[]:
  sequential read -> multiple ints in adjacent cache lines

List<Integer>:
  read ref -> locate Integer -> read value
                  |
                  +-> Integer may sit elsewhere in the heap
~~~

At very large data volumes, **pointer chasing** and metadata bytes can increase cache misses and memory traffic alongside allocation costs.

This does not mean `List<Integer>` is always slow. For small cache-resident lists or infrequent operations, the difference may be negligible. If the domain needs nulls and generic APIs, `List<Integer>` can be the cleaner representation.

## 8. Complete Java 17 Example: Same Result, Two Representations

The following example compares scanning **int[]** and **List<Integer>** over identical data. It **verifies correctness**, and must not be mistaken for a benchmark.

File **BoxingVsPrimitiveDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class BoxingVsPrimitiveDemo {
    static long sumPrimitive(int[] values) {
        long sum = 0L;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    static long sumBoxed(List<Integer> values) {
        long sum = 0L;
        for (Integer value : values) {
            if (value == null) {
                throw new IllegalArgumentException("null is not allowed");
            }
            sum += value.intValue();
        }
        return sum;
    }

    static int[] increasePrimitive(int[] source, int delta) {
        int[] result = source.clone();
        for (int i = 0; i < result.length; i++) {
            result[i] = Math.addExact(result[i], delta);
        }
        return result;
    }

    public static void main(String[] args) {
        int n = 10_000;
        int[] values = new int[n];
        List<Integer> boxed = new ArrayList<>(n);

        for (int i = 0; i < n; i++) {
            int number = 1_000 + i;
            values[i] = number;
            boxed.add(number);  // Boxing when inserting into List<Integer>.
        }

        long a = sumPrimitive(values);
        long b = sumBoxed(boxed);
        if (a != b) {
            throw new AssertionError("Sums do not match");
        }

        int[] increased = increasePrimitive(values, 5);
        if (values[0] != 1_000 || increased[0] != 1_005) {
            throw new AssertionError("Source data was mutated");
        }

        long streamTotal = Arrays.stream(values)
            .asLongStream()
            .sum();
        if (a != streamTotal) {
            throw new AssertionError("Stream sum does not match");
        }

        System.out.println("Element count = " + n);
        System.out.println("Sum = " + a);
        System.out.println("Correctness check: PASS");
    }
}
~~~

Compile and run in a standard JDK 17 environment:

~~~text
javac BoxingVsPrimitiveDemo.java
java BoxingVsPrimitiveDemo
~~~

No incubator modules or special JVM flags are required for this example.

### 8.1. Details to Note in the Example

**boxed.add(number)** requires boxing to pass an `int` into the generic API. With the large, distinct values here, wrappers can become a substantial portion of long-lived data structures.

**sumBoxed** checks for `null` and calls **intValue()**. That expresses an explicit input contract: null elements are forbidden in the collection.

**long sum** allows sums exceeding `int` range. Using **int sum** across many values could overflow and make both versions "agree" on a business-incorrect result.

**increasePrimitive** clones the source to ensure inputs remain unmutated; this is an intentional allocation cost to uphold the contract. When processing large data inside privately owned buffers, in-place updates may be more appropriate.

**Arrays.stream(values).asLongStream().sum()** uses a primitive **IntStream → LongStream** pipeline, avoiding boxing each `int` into `Integer`. Still, Stream has pipeline overhead and must be measured against a `for` loop.

### 8.2. Why Not Time Once with `System.nanoTime`?

A single run is affected by JVM startup, JIT compilation, cache state, and GC. The JIT might even eliminate the computation entirely if its result is unused.

The code above only proves equivalence on sample data. Performance claims require benchmarks with warm-up, repeated trials, and controlled inputs, such as **JMH**.

## 9. Boxing in Streams, Lambdas, and Functional Interfaces

Java offers primitive-specialized stream APIs:

- **IntStream** instead of **Stream<Integer>** when logical elements are `int`.
- **LongStream** instead of **Stream<Long>** when appropriate.
- **DoubleStream** instead of **Stream<Double>** when appropriate.

### 9.1. A Pipeline with Boxing

~~~java
List<Integer> results =
    java.util.stream.IntStream.range(0, 1_000)
        .boxed() // Converts int stream to Stream<Integer>.
        .toList();
~~~

**boxed()** turns a primitive stream into a wrapper stream. **toList()** (available in JDK 17) retains `Integer` references in the returned list, though the JVM may leverage caches or optimize some values.

Never call **boxed()** on a hot path merely to invoke an operator already provided by primitive streams.

### 9.2. A Primitive Pipeline

~~~java
long total =
    java.util.stream.IntStream.range(0, 1_000_000)
        .filter(value -> (value & 1) == 0)
        .asLongStream()
        .sum();
~~~

The pipeline operates on primitive values across specialized stages; it does not require keeping **an `Integer` wrapper per element** in the stream.

**Note:** the expression still constructs/orchestrates pipeline stages, lambdas, and runtime objects per JVM implementation. "No per-value boxing" does not mean "zero allocations."

### 9.3. Primitive Functional Interfaces

Compare:

~~~java
java.util.function.Function<Integer, Integer> boxedDouble =
    value -> value * 2;

java.util.function.IntUnaryOperator primitiveDouble =
    value -> value * 2;

int result = primitiveDouble.applyAsInt(21);
~~~

**Function<Integer,Integer>** accepts and returns wrappers per its generic signature; boxing/unboxing can happen at call boundaries.

**IntUnaryOperator** accepts and returns **int** directly. For repeatedly invoked numeric transformations, specialized functional interfaces reduce intermediate boxing.

Other interfaces include **IntPredicate**, **IntConsumer**, **IntSupplier**, and **ToIntFunction<T>**. Pick the interface matching your data types and contracts.

### 9.4. Streams Are Not Automatically Faster Than Loops

Streams can make filter/map/reduce logic readable; primitive streams avoid per-element wrappers. Actual speed still depends on the JIT, pipeline complexity, dataset size, lambda overhead, and source structure.

**IntStream.parallel()** is also not faster by default: it incurs task-splitting, synchronization, merging, and ordering overhead. Parallelize only when per-element work is large and independent, and verify on real workloads.

## 10. Generics and Collections: Why Can't We Write `List<int>`?

Java generics like **List<T>** do not allow primitive types directly as type arguments. Thus:

~~~java
// List<int> scores;   // Invalid in Java 17.
List<Integer> scores;  // Valid.
~~~

For APIs needing dynamic collection operations, **List<Integer>** is standard. However, if the task scans millions of numbers in a hot loop, consider:

- **int[]** with size/capacity managed by an owning class.
- **IntStream** for sequential primitive processing.
- A primitive-specialized collection library if the project permits that dependency.
- SoA arrays or chunks with primitive columns.

There is no mandatory rule to replace every `List<Integer>` with `int[]`. When counts are small and API flexibility outweighs a few bytes, wrappers are completely reasonable.

### 10.1. `Map<Integer, Integer>` Can Box Both Keys and Values

~~~java
java.util.Map<Integer, Integer> counters =
    new java.util.HashMap<>();

int key = 10_000;
counters.put(key, 1);   // Boxes key and value for the Map API.
~~~

Beyond wrapper references, **HashMap** maintains nodes/buckets and hashing metadata. With millions of numeric keys, overhead can exceed a directly indexed array table.

Still, indexing an array directly by ID makes sense only when IDs occupy a **small, dense range**, or via a compact ID → index mapping. If IDs are sparse or arbitrary, allocating an array up to max ID wastes more memory than a map.

### 10.2. Never Optimize by Losing ID Semantics

Suppose student IDs are arbitrary strings. Switching from **Map<String,Integer>** to **int[]** does not by itself solve looking up an element by ID.

An intermediate design:

~~~text
Student ID -> indexByStudentId
                     |
                     v
               scores[index]
~~~

Lookups still consult the Map, while batch sums or updates scan **int[]** directly.

This exemplifies DOP thinking: **indexes serve lookups**, while **primitive columns serve hot scans**. Keep indexes and columns synchronized, avoiding two independently mutable sources of truth.

## 11. A DOP Example: Columnar Student Data

Suppose each student has an ID, display name, score, and active flag. The system frequently sums scores across hundreds of thousands of students, while only occasionally rendering full profiles.

### 11.1. Record-Oriented Model

~~~java
record StudentRecord(
    String studentId,
    String displayName,
    Integer score,
    boolean active
) {}

List<StudentRecord> students = ...;
~~~

This model works well for an API displaying one student. Yet in a score-summing loop, the program must traverse record references, potentially unbox **Integer score**, and decide whether `null` is valid.

If scores are mandatory and always present, use **int** instead of `Integer` inside the record:

~~~java
record StudentRecord(
    String studentId,
    String displayName,
    int score,
    boolean active
) {}
~~~

Even so, a list of **StudentRecord** remains a list of references to record objects. Changing one field to a primitive removes one source of boxing, but does not yet create SoA.

### 11.2. Columnar Model for the Hot Path

~~~text
studentIds[]      [id0 id1 id2 ...]      (identity data)
scores[]          [s0  s1  s2  ...]      (int[])
activeFlags[]     [a0  a1  a2  ...]      (boolean[])
displayNames[]    [n0  n1  n2  ...]      (cold data)
indexByStudentId  {id -> index}          (derived index)
~~~

The score-summation scan reads only **scores[]** and **activeFlags[]**, never touching display names or per-score `Integer` wrappers.

### 11.3. Example Data-Owning Class

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record StudentInput(String id, String name, int score, boolean active) {}

final class StudentScoreColumns {
    private final String[] ids;
    private final String[] names;
    private final int[] scores;
    private final boolean[] active;
    private final Map<String, Integer> indexById;

    StudentScoreColumns(List<StudentInput> source) {
        Objects.requireNonNull(source, "source");
        int n = source.size();
        ids = new String[n];
        names = new String[n];
        scores = new int[n];
        active = new boolean[n];
        indexById = new HashMap<>();

        for (int i = 0; i < n; i++) {
            StudentInput s = Objects.requireNonNull(
                source.get(i), "student"
            );
            String id = Objects.requireNonNull(s.id(), "id");
            if (indexById.putIfAbsent(id, i) != null) {
                throw new IllegalArgumentException("Duplicate student ID");
            }
            ids[i] = id;
            names[i] = s.name();
            scores[i] = s.score();
            active[i] = s.active();
        }
    }

    long totalActiveScores() {
        long result = 0L;
        for (int i = 0; i < scores.length; i++) {
            if (active[i]) {
                result += scores[i];
            }
        }
        return result;
    }

    int scoreOf(String studentId) {
        Integer index = indexById.get(studentId);
        if (index == null) {
            throw new IllegalArgumentException("Student not found");
        }
        return scores[index.intValue()];
    }

    void addPoints(String studentId, int delta) {
        Integer index = indexById.get(studentId);
        if (index == null) {
            throw new IllegalArgumentException("Student not found");
        }
        int i = index.intValue();
        scores[i] = Math.addExact(scores[i], delta);
    }
}
~~~

In this example:

- **int[] scores** holds hot numeric data without an `Integer` wrapper per score.
- **indexById** uses `Integer` to store **indexes** in a generic `Map`; this is intentional boxing and not always worth eliminating.
- **totalActiveScores** scans contiguous primitive columns; Map lookups stay outside the scan loop.
- **addPoints** updates scores safely using **Math.addExact** to catch integer overflow.
- When an ID is missing, the API throws an exception instead of silently returning `0`.

**Limitations of the example:** the class does not support adding, deleting, or sorting students after construction, and is not thread-safe. Supporting structural changes or concurrent updates requires dedicated ownership, synchronization, and index-maintenance design.

### 11.4. Why Not Eliminate Every Single `Integer`?

For a string-keyed ID index, `Map<String,Integer>` can be clean and maintainable. If one million elements are scanned every frame while IDs are looked up only a few times per second, micro-optimizing Map lookups brings far less value than keeping hot scan data in `int[]`.

**Optimize according to access frequency and scanned data volume**, not simply because you spot the word `Integer` in source code.

## 12. When Is `null` Needed and When Is It Not?

**Integer** is often chosen because it can be `null`, yet `null` must represent a specific business meaning:

- "No score recorded yet."
- "Not applicable."
- "Data not yet synchronized."
- "User hid the value."

These states are not necessarily equivalent. Collapsing all of them into `null` makes downstream handling ambiguous.

### 12.1. Never Use `0` to Encode "Missing" When `0` Is Valid

If a score of `0` is valid, using `int[]` with **0 = no score yet** loses information. You can use:

~~~text
scores[]       int[]
hasScore[]     boolean[]
~~~

or a **BitSet** marking elements that have data:

~~~java
int[] scores = new int[1000];
java.util.BitSet hasScore = new java.util.BitSet(1000);

scores[5] = 0;
hasScore.set(5);

boolean present = hasScore.get(5);  // true: has a score of 0.
~~~

**BitSet** is also an object with management cost; it does not mean zero allocation. Its benefit is encoding presence separately and more compactly than a wrapper list at large scale.

### 12.2. `OptionalInt` vs. `Optional<Integer>`

Java provides **OptionalInt** for a single optional `int` value:

~~~java
java.util.OptionalInt findScore(int studentId) {
    if (studentId < 0) {
        return java.util.OptionalInt.empty();
    }
    return java.util.OptionalInt.of(85);
}
~~~

`OptionalInt` avoids representing the **inner `int` value** as an `Integer` wrapper, though **`OptionalInt` itself is an object** in the API model. Never claim `OptionalInt` is guaranteed zero-allocation on every path.

For millions of potentially missing values, **int[] + bitmap** suits scanning; for an API returning a single result, **OptionalInt** can be cleaner to read.

### 12.3. Converting at Boundaries

A frequently useful layout architecture:

~~~text
JSON / database / UI
    |
    v
DTO allowing null when contract includes missing state
    |
    v
Validate & normalize
    |
    v
Hot data: primitive arrays + validity flags
    |
    v
Batch/SIMD/ECS kernels
~~~

External models stay flexible while hot processing loops operate on pre-validated data laid out for computation.

## 13. GC and Allocation Pressure: What to Observe

### 13.1. A Loop Creating Many Intermediate Wrappers

~~~java
static java.util.List<Integer> incrementAll(
    java.util.List<Integer> source
) {
    java.util.List<Integer> result =
        new java.util.ArrayList<>(source.size());
    for (Integer value : source) {
        if (value == null) {
            throw new IllegalArgumentException("null is invalid");
        }
        result.add(value + 1);
    }
    return result;
}
~~~

Each iteration unboxes to add, then boxes when adding the result to `List<Integer>`. If the output survives long and holds values outside the cache range, live wrappers on the heap increase.

### 13.2. A Primitive Version

~~~java
static int[] incrementAll(int[] source) {
    int[] result = source.clone();
    for (int i = 0; i < result.length; i++) {
        result[i] = Math.addExact(result[i], 1);
    }
    return result;
}
~~~

This version **still allocates a result array**, yet avoids storing a separate `Integer` object per element. It keeps numbers contiguous and clarifies ownership: the source is untouched, and the caller owns the returned array.

**Comparisons must be fair:** both versions must enforce identical null and overflow policies. The first example uses **value + 1** which silently overflows under Java `int` rules, whereas the primitive version uses **Math.addExact** which throws. To benchmark truly equivalent kernels, apply the same checked or unchecked addition rule to both; never mistake a contract difference for a "performance measurement."

### 13.3. Fewer Allocations Do Not Automatically Mean Less Total Time

A program can lower allocations while increasing compute time if it switches to an awkward access structure. Conversely, short-lived objects may be collected cheaply by GC and never bottleneck the system.

Metrics to monitor:

- Bytes allocated per second.
- GC pause count and duration.
- Live heap size after GC.
- Business operation throughput.
- p95/p99 latency.
- Cache misses, memory bandwidth, and CPU profile when tooling permits.

Do not optimize a wrapper in a job that runs once a day while the service's hot path is a database query.

## 14. Batching, SIMD, and How They Differ from Boxing

In Data-Oriented Programming, systems often process many elements with the same operation. Primitive arrays offer a straightforward representation for contiguous scans:

~~~text
int[] scores:
  [70 85 90 100 60 75 ...]

Batch A -> scores[0..B)
Batch B -> scores[B..2B)
...
~~~

### 14.1. Batching Reduces Different Overhead Than Avoiding Boxing

- **Batching** groups multiple items into one API call or task, amortizing setup, requests, and scheduling.
- **Reducing boxing** avoids wrapping numbers in wrapper objects, reducing indirection and allocations.
- **SoA** groups each field into a column, reducing unused bytes loaded.
- **SIMD** executes the same operation across multiple lanes when data and runtime allow.

These four techniques work well together, but are **not synonymous**. A batched `List<Integer>` still uses wrappers; an `int[]` can still be processed item by item; a numeric loop may be auto-vectorized by the JIT without an explicit vector API.

### 14.2. Vectorization Opportunities

Loop:

~~~java
for (int i = 0; i < scores.length; i++) {
    scores[i] = scores[i] + delta;
}
~~~

over `int[]` has contiguous data, a uniform operation, and minimal indirection. The JIT can optimize it, including auto-vectorization under favorable conditions; this is not guaranteed across every JDK or CPU.

In contrast:

~~~java
for (Integer score : scoresList) {
    // Operates on references and unboxing of each Integer.
}
~~~

`List<Integer>`'s layout does not directly provide a contiguous region of primitive `int`s for vector loads, making equivalent SIMD exploitation harder.

### 14.3. Memory Bandwidth May Be the Real Ceiling

If a kernel reads/writes millions of `int`s with very little arithmetic per element, RAM or cache bandwidth can become the bottleneck. Eliminating wrappers and using primitive arrays cuts wasted bytes; however, adding threads or using a Vector API will not necessarily speed up a bandwidth-saturated loop.

**Measure the true bottleneck.** A design optimal for small cache-resident arrays differs from one optimal for multi-gigabyte arrays.

## 15. ECS and Numeric Data Layout in Java

In **Entity-Component-System (ECS)**:

- An Entity represents an ID.
- Components hold data such as Health, Position, and Velocity.
- Systems apply transformations to entities possessing matching component sets.

A system storing:

~~~java
class Health {
    Integer currentHp;
}
~~~

for one million entities may require one million component references plus wrappers and object metadata depending on construction. If every frame `DamageSystem` decrements HP across many entities, you can evaluate a layout like:

~~~java
int[] health;
int[] entityIds;
boolean[] active;
~~~

or store those columns by **chunk/archetype**. Systems scan only the hot columns they need, reducing pointer chasing and enabling batch processing.

### 15.1. Invariants That Must Hold

- Element `i` of `health` and `entityIds` must belong to the same entity.
- When adding, removing, or moving chunks, update the entity-ID-to-slot mapping.
- Handle missing `Health` components via an explicit contract instead of defaulting to `0` if `0` is valid.
- If multiple systems write `Health`, enforce phase ordering, write-ownership regions, or change-merging to avoid data races.

### 15.2. Boxing Is Only One Piece of the Picture

Even after switching to `int[]`, an ECS can remain slow if it queries a hash map per entity in every loop, constantly shuffles components, or contends on shared indexes.

Performance also depends on **layout, algorithms, indexing, lifecycle, scheduling, and actual bytes touched**.

## 16. When Should You Not Replace `Integer` with `int`?

Wrappers express the right contract in several situations:

1. **Nullable values:** `Integer` represents `null` directly; `int` requires a flag or extra encoding.
2. **API integration:** frameworks, reflection, or generic collections demand reference types.
3. **Small datasets:** readability and maintainability outweigh micro-optimizations.
4. **Cold paths:** rarely accessed data gains little from primitive conversion.
5. **Edge data models:** DTOs representing nullable external payloads before validation and ingestion into hot processing.

Conversely, signs worth considering primitives include:

- Hundreds of thousands or millions of numbers read/written frequently.
- Allocation profiles showing heavy **Integer** or wrapper churn on hot paths.
- Growing GC/heap footprint from long-lived wrapper collections.
- Compute loops suffering high cache misses or pointer indirection.
- Targets involving SoA, ECS chunks, or hot numeric kernels verified by measurement.

Never mass-refactor types without checking whether wrappers encode **null**, **API contracts**, or **distinct identity semantics**.

## 17. Benchmarking Boxing/Unboxing Properly

### 17.1. Choose the Right Question First

Ask three independent questions:

1. **Memory:** How much live heap does storing one million numbers take with `int[]` vs. `List<Integer>`?
2. **Allocation:** How many new bytes does building or transforming the data allocate per call?
3. **Speed:** How long do the end-to-end pipeline and compute loop take for each option?

Measuring only **sum** on an already-constructed list hides **list construction cost**. Conversely, including structure creation on every iteration when real code builds once and scans ten thousand times skews the ratio.

### 17.2. JMH Outline

**JMH (Java Microbenchmark Harness)** controls warm-up, forks, and result consumption on the JVM. The outline below illustrates methodology; running it requires adding JMH dependencies and build configuration in a dedicated benchmark project.

~~~java
// Benchmark outline: JMH imports/annotations abbreviated.
@State(Scope.Thread)
public class ScoreBenchmark {
    @Param({"1000", "1000000"})
    public int size;

    private int[] primitives;
    private List<Integer> boxed;

    @Setup(Level.Trial)
    public void setup() {
        primitives = new int[size];
        boxed = new ArrayList<>(size);
        for (int i = 0; i < size; ++i) {
            int v = 1_000 + i;
            primitives[i] = v;
            boxed.add(v);
        }
    }

    @Benchmark
    public long sumPrimitive() {
        return BoxingVsPrimitiveDemo.sumPrimitive(primitives);
    }

    @Benchmark
    public long sumBoxed() {
        return BoxingVsPrimitiveDemo.sumBoxed(boxed);
    }
}
~~~

This outline measures **scanning** pre-built data, not constructing it. To measure allocations when **building `List<Integer>`**, write a separate benchmark for construction; do not mix construction into one side of a scan comparison.

### 17.3. Controlled Conditions

- Use the exact same JDK, JVM arguments, CPU, and heap settings.
- Run sufficient warm-up and multiple forks/repetitions.
- Test small, medium, and cache-exceeding dataset sizes.
- Use values outside wrapper cache ranges when evaluating live-wrapper scenarios.
- Return or consume results to prevent dead-code elimination.
- Separate **allocation**, **GC**, **kernel time**, and **end-to-end time**.
- Enforce identical null, overflow, and input-data policies.
- Never assume the JIT always eliminates boxing or always allocates wrappers.

### 17.4. Reporting Results

| Metric | `int[]` | `List<Integer>` | Meaning |
|---|---:|---:|---|
| Live heap after data setup | Measure | Measure | Storage footprint |
| Bytes allocated during build | Measure | Measure | Construction cost |
| Scan time | Measure | Measure | Hot path |
| GC pauses / GC count | Measure | Measure | GC pressure |
| Cache misses / bandwidth if available | Measure | Measure | Access cost |
| Total application time | Measure | Measure | Implementation decision |

Never invent synthetic numbers as though measured on real hardware. Even if `int[]` wins a microbenchmark, the difference may be irrelevant if the application lacks a matching hot path.

## 18. Common Misconceptions

### 18.1. "Every boxing operation definitely allocates a new object"

False: **Integer.valueOf** caches small values, and the JIT can eliminate temporary objects on certain paths. Distinguish boxing semantics from actual heap allocations.

### 18.2. "`Integer` always lives on the stack"

False as an absolute rule; wrappers can be heap objects referenced from collections. The JVM/JIT optimizes storage freely without committing a fixed location for every variable.

### 18.3. "`Integer a == Integer b` compares values"

When both operands are references, **==** checks identity. Small-number caching hides this bug in simple tests. Use `equals`/`Objects.equals` or null-checked primitive comparisons.

### 18.4. "Unboxing null automatically turns into 0"

No. It throws **NullPointerException**. Model missing data explicitly by contract rather than defaulting null to 0 when 0 carries business meaning.

### 18.5. "Changing every `Integer` to `int` is the best optimization"

Not necessarily. It can erase missing-value semantics, break generic APIs, add conversion cost, or miss the real bottleneck.

### 18.6. "`List<Integer>` is an array of `int`s"

No. `ArrayList<Integer>` holds references, whereas `int[]` holds primitive `int` elements. Footprint and locality can differ drastically.

### 18.7. "`IntStream` is always faster than a `for` loop"

No. Primitive streams avoid per-value boxing, yet still carry pipeline overhead and JIT dependence. Always benchmark.

### 18.8. "Records make wrappers vanish"

No. **record Student(Integer score)** still holds an `Integer` field. Changing to **record Student(int score)** avoids a wrapper for that field, but a list of records still stores references to record objects.

### 18.9. "Fewer allocations are always faster"

No. Copying a huge array every call can consume more memory bandwidth than a few short-lived objects. Measure runtime, live memory, GC, and locality.

### 18.10. "Primitive arrays solve concurrency automatically"

No. If multiple threads write the same slot or readers observe mutating arrays, data races and inconsistent snapshots still occur. Write partitioning and version publication must be designed explicitly.

## 19. Process for Converting a Hot Path

1. **Pick the right hot spot:** profiler confirms wrapper allocation, GC, or indirection is significant.
2. **Document data contracts:** null meaning, valid ranges, order, IDs, overflow, and write permissions.
3. **Keep a tested baseline:** existing `List<Integer>` or DTO produces identical outputs on test datasets.
4. **Isolate conversion boundaries:** keep wrappers at external APIs if needed; convert to primitives at the processing core.
5. **Choose layout:** `int[]` for numeric sequences, or SoA/chunks when only a few fields are scanned heavily.
6. **Encapsulate structural mutations:** inserts, deletes, sorts, and ID mappings must remain consistent.
7. **Choose a null strategy:** disallow null, use a validity bitmap, `OptionalInt` at APIs, or a defined sentinel state.
8. **Trim intermediate boxing:** audit collections, `Stream.boxed`, generic lambdas, and map/reduce steps.
9. **Test correctness:** nulls, overflows, duplicate IDs, large sizes, negative numbers, ordering, and concurrency where relevant.
10. **Measure the full pipeline:** data prep, hot kernel, allocations, GC, layout conversion, and result publication.
11. **Weigh design complexity:** do not keep an optimization saving a few microseconds if it makes APIs brittle and obscure.
12. **Record assumptions:** JDK/JVM, dataset, CPU characteristics, measurements, and conditions requiring re-benchmarking.

The goal of DOP is not "code with zero `Integer`s." It is **data representations aligned with their operations and verifiable contracts**.

## 20. Self-Check Exercises

### Exercise 1. Spotting Boxing and Unboxing

~~~java
int a = 7;
Integer b = a;
int c = b + 2;
b = c;
~~~

**Question:** Identify every boxing/unboxing conversion.

**Hint:** **b = a** boxes; **b + 2** unboxes; **b = c** boxes. Do not infer guaranteed new heap allocations solely from conversion count.

### Exercise 2. Is `==` Comparison Safe?

~~~java
Integer x = 42;
Integer y = 42;
Integer z = 10_000;
Integer w = 10_000;
~~~

**Question:** Why is using **x == y** or **z == w** in business logic to compare values a flawed design?

**Hint:** Both comparisons check identity; small-number caching may yield `true` for the first pair while other values depend on implementation. Compare values with **equals** or null-checked primitives.

### Exercise 3. Unboxing from a Map

~~~java
Map<String, Integer> points = new HashMap<>();
int value = points.get("unknown");
~~~

**Question:** What happens? If `0` is a valid score, how would you model "no score yet"?

**Answer:** Throws **NullPointerException** from unboxing `null`. Do not default missing to `0`; use `Integer` with explicit null checks or `int[]` paired with a validity flag/bitmap.

### Exercise 4. Structural Comparison

A set contains one million integers outside wrapper cache ranges. Describe at least three costs **List<Integer>** can incur compared to **int[]**.

**Hint:** Reference storage, long-lived `Integer` objects, extra indirection/cache misses, plus allocation and GC costs.

### Exercise 5. When Is `Integer` Better?

An API must return "no score yet" distinctly from "score is 0" for a single student per request. Choose **Integer**, **OptionalInt**, or `int` plus a flag, and explain.

**Hint:** All three can express valid contracts; `Integer`/`OptionalInt` suit single-item results cleanly, while `int` + flag suits large collections. Evaluate API clarity and semantics before performance.

### Exercise 6. Finding Boxing in Streams

~~~java
List<Integer> list =
    IntStream.range(0, 1000).boxed().toList();
~~~

**Question:** Which step converts primitives to wrappers? How can you sum from `0` to `999` without materializing `List<Integer>`?

**Hint:** **boxed()**. Use **IntStream.range(0, 1000).asLongStream().sum()**.

### Exercise 7. Primitive-Specialized Functional Interfaces

A pipeline uses **Function<Integer,Integer>** to double one million integers. Propose an interface avoiding boxing at parameter/return boundaries.

**Answer:** **IntUnaryOperator** with **applyAsInt(int)**, paired with primitive inputs where possible.

### Exercise 8. JVM Boxing Optimization

~~~java
static int add(int n) {
    Integer temp = Integer.valueOf(n);
    return temp.intValue() + 1;
}
~~~

**Question:** Can you claim this method definitely allocates an `Integer` on the heap on every call?

**Answer:** No. Wrappers may be cached or the JIT may eliminate the allocation via escape analysis and scalar replacement. Measure on the real runtime.

### Exercise 9. Columnar Scores Problem

A system has `studentId`, `displayName`, `score`, and `active`. Every second it scans all scores, yet rarely reads `displayName`.

**Question:** Propose a DOP layout and list at least three invariants to preserve.

**Hint:** `int[] scores`, `boolean[] active`, ID array/map, and a cold names table; columns must stay index/ID-aligned, no null scores once normalized, and structural updates must maintain indexes.

### Exercise 10. Sum Overflow

There are one million scores, each around 10,000. If summed into an **int total**, what can happen?

**Answer:** The sum (~10,000,000,000) exceeds 32-bit `int` range and silently overflows under Java `int` arithmetic. Use **long total** if the sum fits within `long`.

### Exercise 11. Measuring Actual Object Counts

A profiler shows **Integer.valueOf** appearing in many stack traces. Can you conclude the number of `Integer` allocations equals the number of **valueOf** calls?

**Hint:** No. Caching, JIT, and runtime optimizations affect actual allocations. Measure allocation rate, live objects, GC, and construction paths.

### Exercise 12. When Microbenchmarks Mislead

A team benchmarks `int[]` vs. `List<Integer>` by constructing both structures **inside** the timed method, even though production builds them once and scans 10,000 times.

**Question:** Why is the conclusion unfair? Design a better experiment.

**Hint:** Separate **setup/creation** from **scan**, measuring both weighted by real operational ratios. Include warm-up, identical data, and result verification.

### Exercise 13. Nulls in Generic Collections

A **List<Integer>** contains a `null` element while the summation loop uses **total += value**.

**Question:** Propose two distinct contracts and how to enforce them.

**Hint:** (1) Forbid `null` and throw at the boundary; (2) permit missing data and explicitly skip, report errors, or count missing entries separately. Never silently treat `null` as `0` unless business rules permit it.

### Exercise 14. Boxing and Concurrency

Two threads concurrently execute **counter++** on a shared **Integer counter** variable.

**Question:** Does using `Integer` make the increment atomic? If not, give two ways to handle it.

**Hint:** No. Use data ownership/partitioning, locks, an appropriate atomic counter, or thread-local aggregation followed by merging as required, along with proper publication/visibility.

### Exercise 15. Optimization Decision

An application uses a **List<Integer>** of 200 elements, read a few times per minute. CPU load is dominated by database queries. Should you replace the `List` with a complex custom primitive store?

**Hint:** Usually unjustified. Optimize measured bottlenecks and weigh maintenance cost against real gains. Small datasets work fine with `List<Integer>`.

## Summary

**Boxing** converts a primitive to a wrapper, and **unboxing** extracts a primitive from a wrapper. In Java, these happen implicitly during assignments, arithmetic, generic collections, or conversions between `Stream<Integer>` and `IntStream`. Wrappers allow `null` representation and reference-based APIs, yet in large numeric datasets can bring **references, allocations, metadata, indirection, and GC overhead**.

Never conclude that **every boxing operation always allocates a new `Integer`**: wrapper caches and JIT optimizations can change actual allocations. Likewise, never overlook semantic bugs such as **unboxing `null`**, misusing **`==`** for identity vs. value, or replacing `null` with `0` when `0` is valid.

In **DATA_ORIENTED_PROGRAMMING**, prioritize contracts and access patterns: use wrappers where nullable or generic APIs are needed; use **int[]**, **IntStream**, and **SoA/chunks** when high-volume numeric processing genuinely benefits. Separate edge models from hot paths, maintain consistent ownership and indexes, and measure allocation, GC, locality, and end-to-end latency. **Correct data first, targeted boxing reduction second, and claim optimization wins only after real JVM measurements confirm them.**

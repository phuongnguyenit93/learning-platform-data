# Cost of Copying, Boxing, and String Creation on Hot Paths

On an execution path running thousands or millions of times, a small operation such as creating an integer wrapper, concatenating strings, or copying an array can produce substantial allocations and data movement. Each individual operation looks cheap, yet when multiplied by request volume, record counts, or loop iterations, they drive up allocation rate, garbage collector (GC) pressure, memory bandwidth, and latency.

To optimize properly, separate **allocation** from **copying**. Allocation creates new storage; copying moves data or references into another region. A single operation can do both—for instance, `Arrays.copyOf()` typically creates a new array and copies elements. Another operation may create a view without copying data, such as `ByteBuffer.slice()`. Boxing creates wrapper objects under Java semantics, though some non-escaping allocations may be eliminated by the JIT. Therefore, do not count occurrences of `new` in source code and immediately jump to conclusions about runtime cost.

This lesson focuses on common cost sources on hot paths: boxing/unboxing, string creation, array/collection copying, buffer conversions, and how to measure real allocations with JMH, Java Flight Recorder (JFR), and GC metrics.

## 1. Allocation and Copying Are Two Distinct Cost Categories

### 1.1 Allocation Creates New Storage

When a program creates an object or array, the runtime must provide memory to store its state. In HotSpot, many small objects can be allocated quickly in a **Thread-Local Allocation Buffer (TLAB)**: each thread gets its own allocation region, and a normal allocation simply advances a pointer within that region when space suffices.

TLAB reduces cross-thread contention and usually makes small allocations quite cheap. Even so, allocation still has costs:

- Objects require headers, fields, and alignment per the JVM layout.
- Memory must be initialized per Java semantics, including default field values.
- When a TLAB runs out of space, the runtime may allocate a new TLAB or use another allocation path.
- Large objects may not fit in a TLAB and go through a separate allocation path.
- Long-lived objects increase the live set; short-lived objects increase allocation rate and collection work.

Hence, "TLAB allocation is very fast" does not mean "creating arbitrary numbers of objects is free." Impact typically shows up in total allocated bytes, GC frequency, cache locality, memory bandwidth, and latency under load.

### 1.2 Copying Moves Data or References

Copying can include:

- Copying bytes or elements from one array to another.
- Creating a new collection and copying references from an existing collection.
- Concatenating strings by creating new contents combining data from multiple strings.
- Serializing objects into byte arrays or deserializing back.
- Copying buffers between heap memory, direct memory, and native memory.

Copying can consume CPU and memory bandwidth even when no new object is allocated. Conversely, many operations that allocate a new object also copy data into it.

### 1.3 One Operation Can Both Allocate and Copy

```java
int[] source = {1, 2, 3, 4};
int[] copy = java.util.Arrays.copyOf(source, source.length);
```

`Arrays.copyOf()` creates a new array and copies elements. The cost scales as $O(n)$ with the number of elements, alongside the allocation cost of the target array. For primitive arrays, primitive values are copied; for reference arrays, references are copied while the referenced objects themselves are not cloned.

```mermaid
flowchart TD
    A[Operation on hot path] --> B{Creates new memory?}
    B -- Yes --> C[Allocation and memory initialization]
    B -- No --> D[No new allocation]
    C --> E{Copies data?}
    D --> E
    E -- Yes --> F[CPU and memory bandwidth]
    E -- No --> G[Only creates view or updates state]
    F --> H[Measure bytes/op, allocation rate, and latency]
    G --> H
```

When reading code, ask two separate questions: is new storage created, and how much data is copied? This separation helps locate the real root cause instead of searching only for every `new`.

## 2. Allocation Cost in the JVM and the Role of the JIT

### 2.1 Why Can Small Allocations Be Fast?

HotSpot typically uses TLABs for many small allocations. If the TLAB has room, allocation can be close to advancing a pointer and initializing the object. Fast allocation is one reason Java can use temporary objects while achieving strong performance in many workloads.

Still, a hot path creating 10 million objects per second can generate hundreds of MB or multiple GB of allocations per second depending on object size. GC must then continually process new memory, reducing CPU available to the application due to GC or copying/scanning objects.

Metrics to watch:

| Metric | Meaning |
|---|---|
| Allocation rate | Bytes allocated per second. |
| Bytes per operation (B/op) | Average bytes allocated per business operation. |
| Object allocation count | Number of objects created, useful when many small objects carry significant header overhead. |
| Live set / heap after GC | Objects remaining alive after GC, reflecting memory that must continue to be retained. |
| GC frequency and pauses | Frequency and duration of GC phases. |
| CPU and latency distribution | CPU cost, p50/p95/p99, and variance under rising load. |

A high allocation rate does not automatically mean a memory leak. If short-lived objects are reclaimed consistently and the live set stays stable, it may be a normal workload. Conversely, a steadily climbing post-GC live set can indicate objects are held longer than expected.

### 2.2 Escape Analysis and Scalar Replacement

The JIT can analyze whether an object escapes its usage scope. If the object does not escape and the compiler can replace it with individual field values, **scalar replacement** can eliminate the physical allocation.

```java
final class Coordinate {
    final int x;
    final int y;

    Coordinate(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceSquared() {
    Coordinate point = new Coordinate(3, 4);
    return point.x * point.x + point.y * point.y;
}
```

If `point` is only used inside the method and the JIT proves it can be replaced by two `int` values, the object may not be allocated on the heap. This is an optimization depending on implementation, compilation tier, profiling, and code structure; it is not a Java language guarantee for every object.

If the object is inserted into a collection, returned to a caller, stored in a field, or passed into code the JIT cannot analyze, the object may escape and require actual existence. Do not rely on scalar replacement to guarantee a zero-allocation API; measure on the exact JDK and workload.

### 2.3 Do Not Confuse Temporary Objects with Stack Allocation

When the JIT eliminates an allocation via scalar replacement, do not casually say the object was "moved to the stack." There may be no physical object at all; fields are held in registers or compiler-chosen storage slots. Java provides no portable rule that objects created with `new` are allocated directly on the stack.

## 3. Boxing and Unboxing

### 3.1 Boxing Converts Primitives into Wrappers

Boxing converts a primitive value into its corresponding wrapper object:

| Primitive | Wrapper |
|---|---|
| `boolean` | `Boolean` |
| `byte` | `Byte` |
| `short` | `Short` |
| `char` | `Character` |
| `int` | `Integer` |
| `long` | `Long` |
| `float` | `Float` |
| `double` | `Double` |

Example:

```java
int count = 42;
Integer boxed = count; // autoboxing

Integer explicit = Integer.valueOf(count);
int value = boxed;     // auto-unboxing
```

At the language level, autoboxing corresponds to using conversion methods like `Integer.valueOf()` in the respective contexts. Unboxing reads the primitive value from the wrapper.

### 3.2 Boxing in Generic Collections

Java generics with standard type parameters do not accept primitive types. Therefore, `List<Integer>` stores references to `Integer`, rather than storing `int` values directly like a primitive array.

```java
List<Integer> values = new ArrayList<>();
for (int i = 0; i < 1_000_000; i++) {
    values.add(i); // boxing from int to Integer
}
```

This execution path can create many wrapper objects when values are not cached and allocations are not eliminated by the JIT. Because the collection retains wrappers in its backing array, they escape the loop and usually must exist until entries are removed.

If the data is purely primitive numbers, consider `int[]`, `long[]`, or a specialized primitive-storing structure. This reduces wrapper allocations and pointer dereferences. However, if you need general collection semantics, nullability, or compatible APIs, wrappers may still be appropriate.

### 3.3 Wrapper Caches and Why Not to Compare with `==`

Some wrapper factories like `Integer.valueOf()` cache a range of values. For `Integer`, values from -128 to 127 are cached under the Java contract; implementations may cache additional values.

```java
Integer first = 100;
Integer second = 100;
Integer third = 1000;
Integer fourth = 1000;

System.out.println(first == second); // usually true per mandatory cache
System.out.println(third == fourth); // do not rely on result
System.out.println(third.equals(fourth)); // true
```

`==` checks object identity, not numeric value. Caching can make some `==` comparisons accidentally evaluate to `true`, which does not make `==` a valid way to compare wrappers. Use `equals()`, `compareTo()`, or unbox to primitives where semantics allow.

### 3.4 Unboxing Can Throw `NullPointerException`

Wrappers can be `null`; primitives cannot. Unboxing a null wrapper throws `NullPointerException`:

```java
Integer maybeCount = null;
int count = maybeCount; // NullPointerException
```

On hot paths, consider correctness in addition to runtime cost. If data can be absent, handle nulls explicitly or use primitives alongside a dedicated presence flag/state.

### 3.5 Boxing in Expressions and Generic APIs

Boxing can occur inconspicuously:

```java
List<Integer> numbers = List.of(1, 2, 3);

long sum = 0;
for (Integer number : numbers) {
    sum += number; // unboxing on every read
}
```

If an API takes `Object`, generic `T`, or `Function<Integer, Integer>`, primitives can be boxed when crossing the API boundary. For example, `Function<Integer, Integer>` differs from `IntUnaryOperator`: the former operates on wrappers, while the latter accepts and returns `int`.

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

Function<Integer, Integer> boxedIncrement = x -> x + 1;
IntUnaryOperator primitiveIncrement = x -> x + 1;
```

In large loops, primitive APIs such as `IntUnaryOperator`, `LongConsumer`, and `IntStream` can cut boxing. `OptionalInt` represents a potentially absent `int` without boxing the inner value as `Integer`, though `OptionalInt` itself is still an object and may require allocation if it escapes. Choose APIs by semantics and integration fit, then measure actual differences.

### 3.6 Object Streams vs. Primitive Streams

`Stream<Integer>` processes wrapper objects. `IntStream` processes primitive `int` values:

```java
int[] data = {1, 2, 3, 4, 5};

int boxedStyle = java.util.Arrays.stream(data)
        .boxed()
        .map(value -> value + 1)
        .reduce(0, Integer::sum);

int primitiveStyle = java.util.Arrays.stream(data)
        .map(value -> value + 1)
        .sum();
```

Primitive streams avoid wrappers in intermediate element-processing steps. Still, it is not true that streams are always slow or loops are always fast: pipeline structure, lambdas, data sources, JIT, parallelism, and workload all matter. Measure rather than rewriting all code by an absolute rule.

## 4. String Creation Cost on Hot Paths

### 4.1 `String` Is Immutable

`String` is immutable: concatenation, replacement, or transformation creates new string values per API semantics without modifying the existing object's contents.

```java
String message = "user=";
message += userId;
message += ",status=";
message += status;
```

Each concatenating assignment creates a new string result semantically. The compiler/JIT may optimize certain expressions, yet inside loops, repeated intermediate strings can incur substantial allocation and copying.

### 4.2 String Concatenation with `+`

For a single simple concatenation expression, `+` is usually clear and the compiler can translate it into an efficient concatenation mechanism. Since Java 9, `javac` typically uses `invokedynamic` and `StringConcatFactory` for string concatenation; older versions/compilers may emit `StringBuilder` call chains.

Single-expression example:

```java
String label = "user=" + userId + ", status=" + status;
```

There is no need to replace every `+` with manual `StringBuilder`. The compiler and runtime can optimize a single-evaluation concatenation expression.

### 4.3 Repeated Concatenation Inside Loops

A more notable case is appending to an accumulator variable across many iterations:

```java
String result = "";
for (String part : parts) {
    result += part;
}
```

Each iteration can allocate a new string holding old content plus the new part. As total length grows, existing characters can be copied over and over. For $n$ parts of comparable length, total copied data can scale quadratically as $O(n^2)$.

Use `StringBuilder` to accumulate content into a growable buffer:

```java
StringBuilder builder = new StringBuilder(estimatedLength);
for (String part : parts) {
    builder.append(part);
}
String result = builder.toString();
```

`StringBuilder` usually cuts intermediate strings and cumulative copying. It still allocates a buffer that may resize and eventually creates the resulting `String`. If size can be estimated, passing an initial capacity reduces buffer expansions.

### 4.4 Buffer Expansion Also Carries Copying Cost

When `StringBuilder` runs out of capacity, it needs a larger buffer and copies current contents into the new buffer. That is an allocation plus a copy. Picking an overly large capacity also wastes memory, so estimate reasonably rather than always pre-allocating maximum size.

Do not call `toString()` on every iteration if only the final result is needed:

```java
// Avoid creating an intermediate String every iteration
for (String part : parts) {
    builder.append(part);
    log(builder.toString());
}
```

If logging every state is a business requirement, that allocation is part of the feature. If only the final result is needed, move `toString()` outside the loop.

### 4.5 `String.format`, Formatters, and Regex

Convenience APIs like `String.format()` or compiling a new `Pattern` on every request can add extra allocation and processing work:

```java
for (Record record : records) {
    String line = String.format("%s,%d,%s", record.id(), record.count(), record.status());
    output.append(line).append('\n');
}
```

If formatting happens very frequently with a fixed template, benchmark against direct appending or a properly reused formatter. `Pattern.compile()` should also be hoisted out of hot paths when the pattern does not change:

```java
private static final java.util.regex.Pattern TOKEN =
        java.util.regex.Pattern.compile("[A-Z]{2}-\\d+");

boolean valid(String value) {
    return TOKEN.matcher(value).matches();
}
```

`Matcher` is stateful and should not be shared arbitrarily across threads; creating a matcher per check is usually appropriate. `Pattern` can be shared because it is immutable/thread-safe per API contract.

## 5. String Copies and Conversions Easy to Overlook

### 5.1 `substring()` and Backing Storage

`substring()` returns a string representing the selected content. On modern JDKs, the resulting string usually has its own backing storage for its characters/bytes; do not assume `substring` merely keeps a small view into the entire original string. Implementation history changed: very old JDKs once shared the character array with the original string, but that behavior is not a portable Java contract.

```java
String line = readLargeLine();
String key = line.substring(0, 20);
```

If `substring()` is called millions of times, resulting strings and their backing storage can generate allocations. If you only need to inspect a slice, consider `regionMatches`, `startsWith`, `indexOf`, or operating directly on `CharSequence` when APIs allow.

Example:

```java
if (line.regionMatches(0, "ERROR", 0, 5)) {
    handleError(line);
}
```

This avoids creating a substring solely to test a prefix. If you genuinely need to store the substring as an independent value, creating a new `String` is valid and may be necessary.

### 5.2 Converting `String` to Byte Arrays or Char Arrays

Operations like `getBytes(Charset)`, `toCharArray()`, or `new String(char[])` typically allocate a new array or string and copy/convert contents:

```java
byte[] bytes = text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
char[] chars = text.toCharArray();
```

Charset conversion also performs encoding/decoding, costing CPU and allocations. Perform it only when protocol or API boundaries require byte/char arrays. Always specify an explicit charset, such as `StandardCharsets.UTF_8`, instead of relying on the machine's default charset.

### 5.3 Compact Strings in HotSpot

Since JDK 9, HotSpot uses Compact Strings to store `String` contents in a `byte[]` with a coder indicating Latin-1 or UTF-16 where appropriate. This is an implementation detail aimed at lowering footprint for strings containing only Latin-1 characters.

Applications must not assume `String` always uses `char[]` or always occupies two bytes per character. Java APIs only promise string semantics; internal storage can vary across JVMs and versions.

## 6. Cost of Copying Arrays and Collections

### 6.1 `Arrays.copyOf()` and `System.arraycopy()`

`Arrays.copyOf()` creates a new array of the requested size and copies elements from the original array. `System.arraycopy()` copies data into an existing destination array. The JVM can optimize common copy operations with intrinsics or fast native paths, yet data still must be moved.

```java
int[] expanded = java.util.Arrays.copyOf(values, values.length * 2);
```

This snippet both allocates a larger array and copies all existing elements. If done on every element addition without a capacity strategy, total copied data can grow large. Collections like `ArrayList` already use batch growth strategies; when approximate size is known, initializing with a suitable capacity reduces resizing.

### 6.2 Collection Copies Are Typically Shallow Copies

```java
List<Customer> snapshot = new ArrayList<>(customers);
```

This constructor creates a new backing array/collection and copies references. It does not clone each `Customer`. Both collections have separate structure while pointing to the same `Customer` objects.

This matters for correctness: structural changes to the original list do not automatically alter the snapshot list, yet mutating a `Customer` referenced by both lists remains visible from both sides.

`List.copyOf()` creates an unmodifiable list per API contract and disallows null elements. It also does not deep-copy the object graph. Choosing between copy and view must be driven by ownership, mutability, and isolation requirements, not performance alone.

### 6.3 Defensive Copies May Be Necessary

Copying is not always wasteful. If a class accepts a caller-owned array and stores it directly, the caller can mutate internal data after the constructor completes. Defensive copying protects invariants:

```java
public final class DigestInput {
    private final byte[] bytes;

    public DigestInput(byte[] bytes) {
        this.bytes = bytes.clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }
}
```

Two clones cost allocation and copying, yet may be required to preserve encapsulation. Only omit copying if the ownership contract can be safely changed—for example, explicit ownership transfer or controlled immutable/view APIs.

### 6.4 Views Without Copying Data

Some APIs return views instead of copies:

```java
ByteBuffer view = buffer.slice();
ByteBuffer duplicate = buffer.duplicate();
ByteBuffer readOnly = buffer.asReadOnlyBuffer();
```

These buffers maintain independent position/limit state while usually sharing underlying memory with the original buffer. Modifying bytes through one view is visible from another. `asReadOnlyBuffer()` blocks writes through that view, though underlying data can still change through a writable view.

Views avoid copying large payloads at the cost of more complex ownership and aliasing. You must ensure underlying memory stays alive, is not closed or reused while views remain active, and that threads synchronize access if shared.

## 7. Buffer Copying and I/O Data

### 7.1 Heap Buffers vs. Direct Buffers

`ByteBuffer.allocate()` creates a buffer backed by a heap array per implementation; `allocateDirect()` requests a direct buffer, typically backed by native memory. Direct buffers can help certain native I/O paths by eliminating extra copies across the heap/native boundary, though allocation/deallocation can be more expensive and is subject to direct memory limits.

Do not switch all buffers to direct simply because direct is rumored to be faster. For small buffers, creating and managing direct buffers can cost more than the I/O savings. Reusing buffers or pooling may fit when lifecycle and concurrency are cleanly managed.

### 7.2 Copying Between Buffers

```java
source.get(targetArray);
target.put(sourceBuffer);
```

These operations copy bytes and advance buffer positions. When processing large data, repeated copies across layers (`socket → native buffer → heap buffer → decoder → String`) can become a significant portion of total cost.

Map out the data flow:

```text
Socket / native I/O
        |
        v
Direct ByteBuffer
        |
        | copy
        v
Heap ByteBuffer / byte[]
        |
        | decode UTF-8
        v
String / object model
        |
        | mapping / serialization
        v
Output buffer
```

Every copy or conversion arrow can incur CPU, allocation, and memory bandwidth. If APIs support reading directly into destination buffers or chunked decoding, intermediate data can be cut. However, zero-copy optimizations complicate ownership, lifetime, backpressure, and compatibility; apply them only when profiling proves copying is a bottleneck.

### 7.3 Buffer Pooling

Buffer pools reuse memory rather than allocating continuously. In return, pools must manage:

- Caps on total capacity and buffer count.
- Returning buffers to the pool on all exit paths, including exceptions and cancellations.
- Preventing two requests from writing concurrently into the same borrowed buffer.
- Scrubbing sensitive data before reuse if required.
- Avoiding keeping oversized buffers for small requests after pool inflation.

Pools can lower allocation rate while raising live set and holding memory longer. If a pool is unbounded or buffers are returned with broken lifecycle handling, it can cause memory pressure and subtle data corruption bugs.

## 8. Hidden Allocation Sources on Hot Paths

Beyond `new`, several convenience APIs can create objects or intermediate data:

| Code pattern | Possible cost | What to evaluate |
|---|---|---|
| `list.stream().map(...).toList()` | Pipeline, lambda/captured state, result collection, and intermediate elements depending on types. | Use primitive streams for primitive data; avoid materializing a list if only aggregating. |
| `String.format(...)` | Formatter, buffer, and resulting String. | Compare with direct appending or properly reused formatters. |
| `text.substring(...)` | Resulting String and backing storage depending on JDK. | Use `regionMatches`, indices, or views when only inspecting. |
| `new ArrayList<>(source)` | New collection/backing array and reference copies. | Snapshot only when isolation is needed; consider views/ownership if appropriate. |
| `Integer` in generic APIs | Boxing or unboxing. | Use primitive APIs/arrays if workload and semantics fit. |
| `Optional` in very hot loops | May allocate an object if the JIT does not eliminate it; `Optional<T>` can also hold primitive wrappers. | Do not avoid `Optional` mechanically; `OptionalInt` avoids boxing inner `int` values, though it is still an object itself. Measure. |
| `Pattern.compile()` per request | Compiles regex and allocates related objects. | Reuse immutable `Pattern`; create `Matcher` per use. |
| Capturing lambdas | May allocate closure objects if not optimized away or if they escape. | Use primitive APIs/loops when profiling shows notable allocations. |
| Logging via string concatenation | Strings built even when log level is disabled. | Use parameterized logging; avoid computing expensive arguments when logging is off. |

Not every lambda, stream, or `Optional` necessarily allocates every call. The JIT can inline and eliminate some non-escaping objects. This table lists points to measure, not bans on modern APIs.

### 8.1 Logging and String Construction

Example prone to unnecessary string creation:

```java
logger.debug("Request payload: " + serialize(request));
```

Java evaluates arguments before invoking `debug`, so `serialize(request)` and string concatenation still run even when debug logging is disabled.

Parameterized logging avoids eager concatenation:

```java
logger.debug("Request id={} status={}", request.id(), request.status());
```

However, expressions `request.id()` and `request.status()` are still evaluated at the call site. If building arguments is expensive, check the log level:

```java
if (logger.isDebugEnabled()) {
    logger.debug("Request payload: {}", serialize(request));
}
```

Specific logging APIs may support lazy suppliers differently. Pick the mechanism matching your logging library and avoid logging sensitive payloads.

## 9. Optimizing Hot Paths Without Breaking Semantics

### 9.1 Prefer Reducing Intermediate Data

If a pipeline only needs a sum, do not materialize an intermediate collection:

```java
// Materializes intermediate collection
List<Integer> adjusted = values.stream()
        .map(value -> value + 1)
        .toList();
int sum = adjusted.stream().mapToInt(Integer::intValue).sum();
```

Combine transformation and aggregation:

```java
int sum = values.stream()
        .mapToInt(value -> value + 1)
        .sum();
```

If the source is already a primitive array or specialized primitive list, avoiding boxing from the start can be even more effective. The goal is avoiding materializing data the caller does not need.

### 9.2 Use Reasonable Initial Capacities

When expected element counts are known, supply initial capacity to collections or builders:

```java
List<Event> events = new ArrayList<>(expectedCount);
StringBuilder output = new StringBuilder(expectedCharacters);
```

This can cut resizes and backing storage copies. However, if estimates are wildly oversized or come from untrusted input, upfront allocation can waste memory or risk exhaustion. Clamp estimates to a safe budget.

### 9.3 Pick Primitive APIs When Appropriate

For numeric computations over large datasets, primitive arrays or primitive collections can cut wrappers and pointer chasing:

```java
long total = 0;
for (int value : valuesArray) {
    total += value;
}
```

If data requires nulls, identity, polymorphism, or generic APIs, wrappers may express the model better. Do not sacrifice readability and semantics before measuring significant cost.

### 9.4 Bounded Object Reuse

Reusing a `StringBuilder`, byte buffer, or formatter within a single scope can reduce allocations. Never share mutable objects across requests/threads without synchronization or exclusive ownership. `ThreadLocal` pools must also be bounded because long-lived thread pools can retain large objects for the worker's entire lifetime.

A general-purpose object pool for small objects is rarely faster than TLAB allocation. Pooling adds management logic, extends object lifetimes, can increase cache contention, and prevents timely reclamation. Pool only when initialization/resource cost is high or measurements prove a win.

## 10. Measuring Allocation and Copying with JMH

### 10.1 Why Not Measure with Simple `System.nanoTime()` Loops?

Hand-rolled benchmarks easily go wrong due to:

- Unwarmed JIT or inconsistent compilation tiers.
- Dead-code elimination removing unused results.
- Constant folding turning computations into constants.
- Garbage collection and scheduling noise.
- Fork, class loading, and JVM state differences across runs.
- Accidentally measuring framework, I/O, or setup rather than the target operation.

JMH (Java Microbenchmark Harness) addresses many common JVM benchmarking pitfalls through warmups, measurement iterations, forks, and `Blackhole`.

### 10.2 Example Boxing vs. Primitive Benchmark

This is an illustrative skeleton; the project needs the appropriate JMH dependency/plugin in its build setup:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class BoxingBenchmark {
    private final int[] primitiveValues = new int[10_000];
    private final List<Integer> boxedValues = new ArrayList<>();

    public BoxingBenchmark() {
        for (int i = 0; i < primitiveValues.length; i++) {
            primitiveValues[i] = i + 1_000;
            boxedValues.add(i + 1_000);
        }
    }

    @Benchmark
    public long sumPrimitive() {
        long sum = 0;
        for (int value : primitiveValues) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public long sumBoxed() {
        long sum = 0;
        for (Integer value : boxedValues) {
            sum += value;
        }
        return sum;
    }
}
```

This benchmark compares traversal and unboxing over two pre-built structures; it **does not** measure the cost of allocating `Integer` inside a loop. To measure boxing allocations, design a separate benchmark where wrappers actually escape or are retained while avoiding the cached integer range and dead-code elimination.

When comparing:

1. Use identical data and semantics.
2. Separate setup from measured code if setup is outside the workload.
3. Use multiple forks and sufficiently long warmups.
4. Return results or use `Blackhole` to prevent computation elimination.
5. Measure throughput/latency alongside allocations (`-prof gc` in JMH where supported).
6. Run on the target JDK, flags, CPU, and deployment workload.

### 10.3 Measuring Bytes/Op with JMH

JMH includes a GC profiler in many supported environments:

```bash
java -jar target/benchmarks.jar BoxingBenchmark -prof gc
```

Results report `gc.alloc.rate`, `gc.alloc.rate.norm` (bytes/op), and related metrics. Bytes/op reveals whether a variant is faster due to reduced allocation or merely shifted CPU time.

Do not assume from one microbenchmark that the entire application will speed up by the same ratio. In production, cache hits, payload sizes, concurrency, networking, and GC collectors can alter the outcome.

## 11. Observing Allocations in Applications with JFR

Java Flight Recorder records runtime events with typically low overhead under appropriate settings. JFR allocation sampling can show which classes are allocated, which stack traces create objects, and where allocation pressure sits.

On JDKs supporting JFR, start a recording:

```bash
java -XX:StartFlightRecording=filename=allocation.jfr,settings=profile,duration=60s \
     -jar service.jar
```

Or attach to a running process with `jcmd`:

```bash
jcmd <pid> JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
```

Open the file with Java Mission Control and inspect allocation views, object classes, stack traces, GC, and threads. You can use the `jfr` tool to print events:

```bash
jfr print --events jdk.ObjectAllocationSample allocation.jfr
```

`jdk.ObjectAllocationSample` is a sampling event and does not necessarily record every allocation. Sample data helps spot hotspots; do not sum sample counts as exact object counts without understanding the recording's sampling semantics.

A practical analysis workflow:

1. Capture a recording during a representative workload window.
2. Locate classes with high allocation pressure.
3. Inspect stack traces to find methods creating objects.
4. Determine whether allocations stem from boxing, Strings, arrays, collections, serializers, or frameworks.
5. Cross-check with GC logs and p95/p99 latency.
6. Test a small change, capture a new recording, and compare allocation rate, B/op, CPU, and latency.

JFR recordings can contain class names, stack traces, application details, and sensitive data depending on events. Store and share them in accordance with your system's data protection policies.

## 12. Connecting Allocation to GC and Latency

A high allocation rate makes newly allocated regions fill up faster. The collector must run more cycles or perform more concurrent work to reclaim space. Impact depends on the collector, live set, heap size, and allocation rate.

Different scenarios:

| Observation | Possible interpretation | What to inspect |
|---|---|---|
| High allocation rate, stable live set | Many short-lived objects; GC reclaims steadily. | Find object-creating hot paths and check if B/op can drop without adding complexity. |
| High allocation rate, rising GC CPU | Allocation rate forces the collector to work harder. | JFR allocation samples, GC logs, bytes/op, buffers/strings/boxing. |
| Post-GC heap climbs steadily | Objects live longer, caches/queues hold references, or a leak exists. | Heap dump, dominator tree, GC roots, and retained size. |
| High copied bytes, low allocation | Likely copying into reused buffers or native memory. | CPU/memory bandwidth profiles, trace I/O paths and buffer operations. |
| p99 rises alongside longer GC pauses | Pauses may contribute to tail latency. | Correlate JFR timestamps, GC logs, and request latency. |
| Direct memory grows while heap stays stable | Native/direct buffers grow or are unreleased. | Track direct memory, buffer pool metrics, and lifecycles. |

Not every allocation causes an immediate pause. Some collectors perform most work concurrently; nonetheless, allocation pressure can still raise CPU usage, contend for memory bandwidth, or make it harder for the collector to keep pace.

## 13. Combined Example: Optimizing Record Processing

Suppose a service reads many records, converts each record into a CSV line, and sums total quantities.

Version creating heavy intermediate data:

```java
List<Integer> quantities = new ArrayList<>();
String output = "";

for (Record record : records) {
    quantities.add(record.quantity()); // boxing
    output += record.id() + "," + record.quantity() + "\n"; // intermediate strings
}

int total = quantities.stream().mapToInt(Integer::intValue).sum();
```

Points to examine:

- `List<Integer>` requires wrapper references and may allocate `Integer` objects.
- `output += ...` inside a loop can create many intermediate strings and repeatedly copy accumulated contents.
- `quantities` materializes data just to compute a sum, even though summing can happen directly inside the loop.
- `StringBuilder` or an output buffer needs a reasonable capacity if size can be estimated.

Version reducing intermediate data:

```java
StringBuilder output = new StringBuilder(estimatedCharacters);
long total = 0;

for (Record record : records) {
    int quantity = record.quantity();
    total += quantity;

    output.append(record.id())
          .append(',')
          .append(quantity)
          .append('\n');
}

String csv = output.toString();
```

This version avoids creating a wrapper list just to sum values and avoids allocating a new `String` on each loop iteration. `StringBuilder` still allocates a buffer and `toString()` builds the final result; if output is huge, write directly to a `Writer`, channel, or chunked buffer to avoid holding the entire output on the heap.

The second version is not automatically superior in every dimension. If the output must stay in memory, creating the final `String` is necessary cost. If `Record.id()` creates new strings or complex formatting, profile that part as well. Measure under identical semantics and representative payloads.

## 14. Checklist for Evaluating a Hot Path

When observing high CPU, heavy GC, or unstable latency, check in sequence:

1. **Identify the hot path:** which methods are called most frequently or consume the most time?
2. **Measure allocation:** what are bytes/op, allocation rate, and the top allocated classes?
3. **Look for boxing:** are primitives crossing generic/object APIs or wrapper collections?
4. **Look for String churn:** is there loop concatenation, per-record formatting, substring slicing, or repeated encoding/decoding?
5. **Look for copying:** are array resizes, defensive copies, collection snapshots, buffer copies, or serialization necessary?
6. **Check ownership:** is copying protecting mutable data from unintended mutation?
7. **Check the JIT:** do objects escape, can the JIT scalar-replace them, and are benchmarks warmed up?
8. **Measure after changes:** compare B/op, allocation rate, GC CPU, p95/p99, throughput, and footprint.
9. **Check concurrency load:** a single-threaded optimization may increase contention or retain buffers longer when running across many threads.

## 15. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Every `new` has exact heap allocation cost matching source code. | The JIT can eliminate some non-escaping allocations; measure at runtime. |
| TLAB allocation is free. | It is typically fast yet still generates allocated bytes and can increase GC pressure. |
| Array copying is always slow because of Java loops. | The JVM can optimize `System.arraycopy`; data still has to move and target arrays may still be allocated. |
| `Integer` and `int` are interchangeable with zero cost. | Boxing/unboxing can allocate wrappers, hit caches, or throw NPE on unboxing null. |
| `==` compares wrapper values. | It compares identity; use `equals()` or primitive comparisons. |
| String concatenation with `+` is always bad. | A single simple concatenation expression is usually optimized by the compiler; cumulative concatenation in loops is what to check. |
| `StringBuilder` performs zero allocations. | The builder has a buffer, can resize, and `toString()` allocates the result. |
| `substring()` is always a zero-copy view. | There is no such guarantee; modern JDKs typically store substring content independently. |
| `List.copyOf()` deep-copies every element. | It returns an unmodifiable list without cloning element object graphs. |
| Direct buffers are always faster than heap buffers. | Gains depend on workload, size, I/O, and lifecycle/native memory overhead. |
| Object pools are always faster than TLAB allocation. | Pools can increase contention, live set, and complexity; use only with evidence. |

## 16. Key Takeaways

- Allocation creates new memory; copying moves data or references. One operation can do both.
- TLAB makes many small allocations fast, yet high allocation rates still pressure GC and memory bandwidth.
- Escape analysis/scalar replacement can eliminate non-escaping allocations; this is a JIT-dependent optimization, not a guarantee for every object.
- Boxing puts primitives into wrappers; generic collections and object APIs can introduce hidden boxing/unboxing. Primitive arrays/APIs cut wrappers where suitable.
- Wrapper caches mean some values share objects; never use `==` to compare wrapper values.
- `String` is immutable; `+` in a single expression is typically optimized, while cumulative concatenation in loops can create many intermediate strings and repeated copies.
- `StringBuilder` cuts intermediate Strings yet still incurs buffer allocation, resizing, and `toString()` output.
- Array/collection copies may be needed to protect ownership; views avoid copies but introduce aliasing and lifecycle management requirements.
- Direct buffers and FFM native memory have separate lifecycles; pools pay off only when bounds, ownership, and concurrency are properly managed.
- Use JMH for benchmarks with warmup/forks/`Blackhole` and `-prof gc` to measure B/op; use JFR to locate allocation stacks in realistic workloads.
- An optimization is only confirmed when comparing identical semantics, representative load, allocation rate, GC, CPU, throughput, and tail latency.

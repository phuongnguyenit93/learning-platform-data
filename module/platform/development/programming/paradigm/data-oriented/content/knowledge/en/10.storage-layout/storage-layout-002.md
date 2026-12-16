# Primitive Arrays and Wrapper Collections

In **Data-Oriented Programming (DOP)**, the same sequence of values can be represented by multiple structures that carry very different costs in memory, allocation, access patterns, and state control. In Java, `int[]` stores primitive elements directly, whereas `List<Integer>` stores **references to wrapper objects** to provide a generic collection interface. Both can express a "list of integers," yet they are not equivalent in storage layout or semantics.

This lesson belongs to the **Storage Layout** chapter of the `DATA_ORIENTED_PROGRAMMING` module. We will compare primitive arrays, wrapper arrays, and generic collections, analyze *boxing/unboxing*, handle missing data, and protect immutability boundaries. From there, we choose readable structures at API boundaries and structures suited for **memory locality, ECS, batch processing, or SIMD** in performance-critical steps—only after measuring on the actual problem.

After this lesson, you will be able to:

1. Explain the differences between `int[]`, `Integer[]`, and `ArrayList<Integer>`.
2. Analyze the role of boxing, references, CPU cache, and the garbage collector (GC).
3. Identify `null` bugs, `NullPointerException` on unboxing, reference comparison pitfalls, and API conversion mistakes.
4. Choose ways to represent missing data **without conflating it with 0**.
5. Design a primitive-array processing core with a clear contract that does not leak mutable buffers.
6. Evaluate when converting to contiguous arrays or SoA pays off and when it does not.

## 1. Two Layers of Decision: Logical Contract and Physical Layout

Before optimizing, define **what a business value means**: item quantity, milliseconds, bytes, temperature, VND currency, or an identifier. Only then choose how to represent it in memory.

For example, an inventory measurement series across four checks:

```text
Time:           T1   T2   T3   T4
Quantity:       12   ?    0    7
```

The meaning here is:

- `12`: measured, 12 items in stock.
- `?`: no data yet, **distinct from** 0.
- `0`: measured and confirmed out of stock.
- `7`: measured, 7 items in stock.

With only `int[]`, you cannot place `null` in a slot. You must choose a **missing-data rule**: forbid missing values, use an auxiliary presence structure, or change the representation. If using `List<Integer>`, `null` can represent missing values, but you must guard against accidental unboxing failures.

| Question | Logical / contract layer | Physical layer |
| --- | --- | --- |
| What does each element mean? | Stock count, unit is one item | `int`, `Integer`, or a field in a record |
| Can values be missing? | Yes; must distinguish unmeasured from 0 | `null` or a bitset/validity bitmap |
| Where is data mutated? | Only when building a new snapshot, or exclusively owned by a collector | Mutable array, mutable list, exclusive buffer |
| What are the primary operations? | Sum, min/max, filter missing values | Loop over `int[]`, `IntStream`, iterator |
| Scale and frequency? | Millions of numbers, read repeatedly | Must measure size and cache locality |

**DOP principle:** use data contracts to preserve exact meaning; allow hot processing paths to pick another storage layout without losing units, validity, or missing-data state.

## 2. Primitive Arrays, Wrapper Arrays, and Collections

Java has eight primitive types: `boolean`, `byte`, `short`, `int`, `long`, `float`, `double`, and `char`. Their corresponding wrapper types are `Boolean`, `Byte`, `Short`, `Integer`, `Long`, `Float`, `Double`, and `Character`.

Three ways to represent a sequence of integers:

```java
int[] primitive = {10, 20, 30};

Integer[] wrapperArray = {10, 20, 30};

List<Integer> boxedList = new ArrayList<>();
boxedList.add(10);
boxedList.add(20);
boxedList.add(30);
```

**`int[]`** is an array object on the Java heap, whose **elements are raw `int` values**, not references to `Integer` objects. Each `int` element holds 32 signed bits and cannot be `null`.

**`Integer[]`** is an array object containing *reference slots*. Each slot can point to an `Integer` object or hold `null`.

**`ArrayList<Integer>`** holds an internal backing array for `Integer` references while managing logical size, capacity, and `add`, `remove`, `get` operations. `ArrayList` may also reserve extra capacity to avoid resizing the backing array on every append.

```mermaid
flowchart TB
    subgraph A["int[]: integer elements inside a single array"]
      A0["10"] --- A1["20"] --- A2["30"]
    end
    subgraph B["Integer[] or ArrayList backing reference array"]
      R0["ref 0"] --- R1["ref 1"] --- R2["ref 2"]
    end
    R0 --> I0["Integer(10)"]
    R1 --> I1["Integer(20)"]
    R2 --> I2["Integer(30)"]
```

The diagram illustrates **reference relationships**, not a guarantee that every wrapper is a separate object or allocated in the exact positions drawn. The JVM can reuse cached wrappers, and the JIT can eliminate some unobservable allocations. Nevertheless, **a reference slot does not store an `int` value directly** the way an `int[]` element does.

### Comparison Table

| Criterion | `int[]` | `Integer[]` | `ArrayList<Integer>` |
| --- | --- | --- | --- |
| Directly stored element | `int` | Reference to `Integer` | Reference to `Integer` in backing array |
| Allows `null`? | No | Yes | Yes, unless forbidden by API/policy |
| Length / capacity | Fixed length | Fixed length | Logical size can grow/shrink |
| Per-element access overhead | Low, no boxing when reading/writing `int` | Dereference and possible unboxing | Dereference plus container operations |
| Compatibility with Java generics | Cannot write `List<int>` in standard Java generics | `Integer` works with generics | `List<Integer>` is a standard interface |
| Mutable contents | Yes, `array[i] = ...` | Yes | Yes if the list is mutable |
| Numeric value layout | Contiguous inside array | Numeric objects may be scattered on the heap | Similar to reference array, plus container overhead |
| Common fit | Arithmetic loops and large datasets | APIs requiring object arrays or nullable values | Business APIs, add/remove logic, collection frameworks |

Standard Java generics accept reference types, so `List<int>` is invalid; `List<Integer>` is valid. A primitive array is a distinct array object type and does not automatically become a `List<Integer>`.

## 3. Why Memory Layout Can Change Speed

### 3.1. Per-Element Cost

For an `int[]` with `N` elements, the element payload alone takes about **`4 × N` bytes**. The array object also has a header, length field, and JVM-defined alignment padding.

For `Integer[]` or `ArrayList<Integer>`, you must account for:

1. Storage for **`N` references** (reference size depends on JVM configuration).
2. Referenced **`Integer` objects**, unless shared or optimized away from the heap.
3. Array header, wrapper object headers, memory alignment, and collection internals.
4. Spare capacity in `ArrayList` when larger than the actual element count.

An example to build intuition, **not a guaranteed measurement**: with **1,000,000 elements**, the payload of `int[]` is about **4 MB** (roughly **3.81 MiB**). On certain 64-bit HotSpot configurations with compressed references, references can take 4 bytes per slot and an `Integer` commonly takes around 16 bytes after alignment. If nearly every element uses a distinct wrapper object, references plus wrappers already total around **20 MB**, excluding headers and spare capacity. Actual numbers depend on **JDK, JVM, alignment, boxing cache, JIT optimizations, value distribution, and how you measure**.

Never claim "`List<Integer>` always costs exactly 5x `int[]`." Small values can hit cached shared wrappers; in optimized hot code, the JVM may eliminate allocations. The goal of the example is to understand **the sources of cost**, not assert a universal ratio.

### 3.2. CPU Cache and Sequential Access

When scanning an `int[]`, consecutive values sit right next to each other. A 64-byte cache line common on many CPUs can hold **16 4-byte `int` elements** under favorable alignment, ignoring boundary splits.

With a wrapper array, the CPU may have to:

1. Read the reference from the backing array.
2. Follow it to the heap region holding the `Integer` object.
3. Read the integer value from that object.

Wrapper objects are not required to be adjacent, which can increase non-sequential memory accesses, cause **pointer chasing**, cache misses, or pressure on the memory subsystem. How large the effect is depends on data, algorithm, cache state, and the JVM.

### 3.3. Allocation and Garbage Collector

If a pipeline repeatedly creates millions of new `Integer` objects during a map/filter/aggregation step, it can increase:

- The number of objects to allocate and track.
- Pressure on the heap and the GC young generation.
- Collection or object-relocation costs.
- Latency variance, especially under concurrent requests.

However, **not every boxing operation allocates a new object**. The JVM caches a range of `Integer` values, and the optimizer can elide allocations in suitable contexts. Therefore, use **allocation profilers, heap profilers, and warmed-up measurements** instead of guessing from syntax.

## 4. Boxing and Unboxing: Convenient but Risky

**Boxing** converts a primitive value into its wrapper type. **Unboxing** extracts the primitive value from a wrapper object. Java performs both automatically where code requires it.

```java
int quantity = 7;
Integer boxed = quantity; // Autoboxing, similar to Integer.valueOf(quantity).
int plain = boxed;        // Unboxing, similar to boxed.intValue().

List<Integer> quantities = new ArrayList<>();
quantities.add(quantity); // Autoboxing when adding int to List<Integer>.
int first = quantities.get(0); // Unboxing when reading Integer into int.
```

### 4.1. `null` Fails on Unboxing

```java
List<Integer> values = new ArrayList<>();
values.add(null);

Integer maybeValue = values.get(0); // null: still valid for Integer.
// int value = values.get(0);       // Throws NullPointerException on unboxing.
```

Thus, if `null` means "unmeasured," you must **handle it as an explicit data branch** rather than waiting until summation fails. If `null` is disallowed, validate and reject it immediately at the boundary.

### 4.2. Compare Values, Do Not Rely on Wrapper Identity

```java
Integer a = 1000;
Integer b = 1000;

boolean equalValue = a.equals(b); // true: same value.
boolean sameObject = (a == b);    // Reference comparison; do not use for value equality.

int x = a;
int y = b;
System.out.println(x == y);       // true: compares two ints.
```

By the Java specification, `Integer.valueOf` must cache at least a small range of values, commonly cited as **-128 to 127**; a JVM may cache beyond that. Consequently, `a == b` on two `Integer`s sometimes happens to be true due to object reuse and sometimes false despite equal values. Use `equals` after handling `null`, or unbox when values are guaranteed non-null.

### 4.3. Default Values and Missingness

```java
int[] readings = new int[3];
System.out.println(readings[0]); // 0.

Integer[] nullableReadings = new Integer[3];
System.out.println(nullableReadings[0]); // null.
```

A newly allocated `int[]` is zero-filled (**0**), which is not proof that every slot was measured. In many domains, 0 is a valid value. Do not use 0 as a sentinel if 0 is a valid measurement.

Options when nullable data is needed:

- Keep `List<Integer>` or `Integer[]` at the boundary and check `null` before computing.
- Use `int[]` paired with a `BitSet` or validity bitmap to distinguish present slots.
- Use a record pairing `value` and `present` for small sets where readability takes priority.
- Choose a sentinel only when the valid domain guarantees the sentinel **cannot occur** and the contract enforces it.

## 5. Pitfalls Converting Between Arrays and Collections

### 5.1. `Arrays.asList(int[])` Does Not Produce `List<Integer>`

```java
int[] source = {3, 5, 7};

List<int[]> oneElement = Arrays.asList(source);
System.out.println(oneElement.size()); // 1.
System.out.println(oneElement.get(0) == source); // true.
```

`Arrays.asList` accepts reference-type elements via generic varargs. An `int[]` is **a single array object** rather than multiple `Integer` objects, so the result here is a list **containing one `int[]` element**.

If you truly need a `List<Integer>`, convert each element:

```java
int[] source = {3, 5, 7};
List<Integer> boxed = Arrays.stream(source)
    .boxed()
    .toList(); // Java 16+, returns an unmodifiable list.

int[] restored = boxed.stream()
    .mapToInt(Integer::intValue)
    .toArray();
```

`boxed()` converts from a primitive stream to an object stream; restoring requires unboxing. If the source `List<Integer>` contains `null`, `mapToInt(Integer::intValue)` will throw `NullPointerException`.

### 5.2. Distinguishing Fixed Length, Logical Size, and Immutability

- `int[]` has fixed length, but individual elements are mutable.
- `Arrays.asList(Integer...)` returns a fixed-size list **backed** by the passed-in array; `set` modifies the underlying array element, while `add/remove` are typically unsupported.
- `ArrayList<Integer>` supports adding/removing elements and can hold `null`.
- `List.of(...)` and `List.copyOf(...)` create unmodifiable lists that **reject `null` elements**. They do not automatically make nested objects deeply immutable; for `Integer`, the wrapper itself is immutable.
- `Collections.unmodifiableList(list)` only provides an **unmodifiable view through that interface**; if another reference to the underlying list exists, the view's contents can still change.

An `int[]` is passed by reference (object reference value). Recipients can mutate its elements; declaring a method parameter or field `final int[] values` **does not** freeze the array's elements.

### 5.3. Do Not Assume Every `List` Has O(1) Indexed Access

`ArrayList.get(i)` is typically constant-time indexed access, whereas `LinkedList.get(i)` traverses the list. A loop using `get(i)` over a large `LinkedList` can degrade to **O(N²)** complexity. When you only need to iterate elements, use `for-each` or an iterator so you do not inadvertently depend on a specific backing structure.

## 6. Complete Example: Quantity Snapshot with Missing Data

We receive a `List<Integer>` from an adapter because the API may send `null` for incomplete measurements. In the core, we want fast summation over `int[]` **without losing the meaning of null**.

Contract:

1. Each element is an item count, **unit is one item**; every recorded value must be ≥ 0.
2. `null` means "no data yet," **not** a quantity of 0.
3. The input list is stable during conversion; no concurrent mutation occurs elsewhere.
4. After conversion, a snapshot exclusively owns two structures: `int[] values` and `BitSet present`.
5. Never expose the raw array or mutable bitmap externally; reads return an `OptionalInt` or a defensive copy.
6. Sum only positions marked present, using `long` to reduce `int` overflow risk.

### 6.1. Java 17 — Standalone Runnable Snapshot Class

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.BitSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalInt;

public final class PrimitiveBatchDemo {
    public static final class QuantityBatch {
        private final int[] values;
        private final BitSet present;

        // Only called from factory with newly created values and present
        // that have not escaped outside.
        private QuantityBatch(int[] values, BitSet present) {
            this.values = values;
            this.present = present;
        }

        public static QuantityBatch fromNullable(List<Integer> input) {
            Objects.requireNonNull(input, "input");
            int[] values = new int[input.size()];
            BitSet present = new BitSet(input.size());

            int index = 0;
            for (Integer boxed : input) {
                if (boxed != null) {
                    int number = boxed; // Unbox after null check.
                    if (number < 0) {
                        throw new IllegalArgumentException(
                            "Negative quantity at index " + index);
                    }
                    values[index] = number;
                    present.set(index);
                }
                index++;
            }
            // Adapter guarantees input is not mutated while reading.
            return new QuantityBatch(values, present);
        }

        public int size() {
            return values.length;
        }

        public OptionalInt valueAt(int index) {
            Objects.checkIndex(index, values.length);
            return present.get(index)
                ? OptionalInt.of(values[index])
                : OptionalInt.empty();
        }

        public int presentCount() {
            return present.cardinality();
        }

        public int missingCount() {
            return size() - presentCount();
        }

        public long sumPresent() {
            long total = 0L;
            for (int i = 0; i < values.length; i++) {
                if (present.get(i)) {
                    total += values[i];
                }
            }
            return total;
        }

        // If exporting a numeric array, return a copy instead of leaking the buffer.
        // Callers still need presence info to know which 0s are "missing".
        public int[] valuesCopy() {
            return values.clone();
        }
    }

    public static void main(String[] args) {
        List<Integer> incoming = new ArrayList<>(
            Arrays.asList(12, null, 0, 7));
        QuantityBatch batch = QuantityBatch.fromNullable(incoming);

        // Source modified after taking snapshot.
        incoming.set(0, 999);

        System.out.println(batch.size());          // 4.
        System.out.println(batch.presentCount());  // 3.
        System.out.println(batch.missingCount());  // 1.
        System.out.println(batch.sumPresent());     // 19.
        System.out.println(batch.valueAt(0));      // OptionalInt[12].
        System.out.println(batch.valueAt(1));      // OptionalInt.empty.
        System.out.println(batch.valueAt(2));      // OptionalInt[0].

        int[] exported = batch.valuesCopy();
        exported[0] = 777;
        System.out.println(batch.valueAt(0));      // Still OptionalInt[12].
    }
}
```

**Explanation:** `QuantityBatch` keeps mutable arrays **within exclusive ownership**. Outside callers only observe results via non-mutating methods or receive copies. Because the constructor is private and arrays are allocated inside the factory, no reference to the two new buffers escapes before the constructor captures them. Never add a getter `int[] values()` returning the raw internal array: that would break the snapshot contract.

`OptionalInt` expresses "an int or empty" without allocating an `Integer` for each returned value. It does not imply vectorized execution; it is an API choice so missing-data semantics are not lost.

### 6.2. Why Not Use an Array with a Negative Sentinel?

You could pick `-1` to mean missing if the contract strictly guarantees `quantity ≥ 0`. However, if the system later allows negative adjustment quantities (e.g., inventory deltas), that sentinel collides with valid values. `BitSet` decouples **presence state** from **numeric value**, making unit and domain changes far less error-prone.

A validity bitmap uses roughly **one bit per element** for the bitmap payload, plus object/structure overhead. Compared to boxing every element, this is often more compact for large numeric sets, though you should measure for small batches or sparse random lookups.

### 6.3. When Missing Data Is Forbidden

If the contract specifies all measurements must be present, the adapter should reject `null` and convert to a plain `int[]`:

```java
static int[] toRequiredIntArray(List<Integer> input) {
    Objects.requireNonNull(input, "input");
    int[] result = new int[input.size()];
    int i = 0;
    for (Integer boxed : input) {
        if (boxed == null) {
            throw new IllegalArgumentException("Missing data at index " + i);
        }
        result[i++] = boxed; // Safe unboxing after check.
    }
    return result;
}
```

This conversion still allocates a new array: a cost to factor in if called very frequently. If source data is already an `int[]` with clear ownership, there is no need to convert to a list and back to an array.

## 7. Computing Over Primitive Data: Correct First, Fast Second

A classic mistake is summing with `int` and overflowing:

```java
int[] numbers = {1_500_000_000, 1_500_000_000};

int wrong = 0;
for (int n : numbers) wrong += n; // int overflow.

long correct = 0L;
for (int n : numbers) correct += n;
System.out.println(correct); // 3000000000.
```

Choosing `long` does not make every calculation unconditionally safe: with large multiplications, unbounded inputs, or mixed units, you must still determine result bounds and check with `Math.addExact`, `Math.multiplyExact`, or `BigInteger` as required.

For data such as currency, do not switch to `float[]` merely because each element uses fewer bytes than `int` (or `long`). `float` uses binary floating-point representation and can lose accuracy required for reconciliation; choose integer minor units, decimal types, or an appropriate contract.

### 7.1. Loops and Primitive Streams

```java
int[] quantities = {2, 4, 6};

long byLoop = 0;
for (int q : quantities) byLoop += q;

long byStream = Arrays.stream(quantities)
    .asLongStream()
    .sum();
```

`IntStream` and `LongStream` express numeric processing without requiring elements to be converted to `Integer` or `Long` at the stream API level. However, streams are **not automatically** faster than loops: pipeline setup overhead, JIT optimization, dataset size, and branching still matter. `IntStream.sum()` returns `int` and can overflow; `asLongStream().sum()` returns `long` in the example.

## 8. When Are Wrapper Collections Still a Good Choice?

Do not treat `List<Integer>` as a bad design. Many Java APIs and frameworks are built around generic collections because they offer expressiveness and interoperability.

| Scenario | Usually sensible choice | Reason |
| --- | --- | --- |
| HTTP/JSON parsing with nullable numbers | `List<Integer>` or input record with optional fields | Easy to represent missing state and validate. |
| Small list with frequent resizing | `ArrayList<Integer>` | Simple API, easy add/remove, negligible overhead. |
| Repeated arithmetic across millions of values | `int[]`, `long[]`, `double[]` per contract | Reduces pointer chasing and boxing on the hot path. |
| Large-scale nullable numeric data | Primitive array + bitmap or columnar format with validity | Separates values from missing state with compact layout. |
| Interfacing with an API requiring `Collection<Integer>` | `List<Integer>` at adapter | Meets interface contract; control conversion cost at boundary. |
| Multi-attribute data processed record-by-record | Object/record (AoS) | Readable and preserves field relationships. |
| Same operation on a few columns across millions of rows | Columnar primitive arrays (SoA) | Improves locality and may vectorize better on some platforms. |

**Pragmatic rule:** prefer the simplest representation that satisfies the contract. If a profiler shows boxing, object churn, or cache misses taking a significant share of time, change the layout **right at the high-load path**, without rewriting the whole system.

## 9. Connections to AoS, SoA, ECS, Batching, and SIMD

### 9.1. From Business Records to Columnar Arrays

Suppose each inventory item has an ID, quantity, and price:

```java
record Item(int productId, int quantity, long priceVnd) {}

List<Item> items = List.of(
    new Item(101, 2, 12_000L),
    new Item(102, 4, 5_000L));
```

This is a readable per-record representation, often called **Array of Structures (AoS)** at the logical model level. If a loop only needs quantities and prices, you can switch to **Structure of Arrays (SoA)**:

```java
int[] productIds = {101, 102};
int[] quantities = {2, 4};
long[] pricesVnd = {12_000L, 5_000L};

long revenueVnd = 0L;
for (int i = 0; i < quantities.length; i++) {
    revenueVnd = Math.addExact(
        revenueVnd,
        Math.multiplyExact((long) quantities[i], pricesVnd[i]));
}
System.out.println(revenueVnd); // 44000.
```

In SoA, **all columns must share the same row-index convention**. Filtering, sorting, deleting, or moving one column while forgetting the others mismatches fields between two products. In an ECS, changes to entities/components and the `entityId → rowIndex` table must also stay synchronized; array indexes are not automatically durable identifiers.

### 9.2. Batching and SIMD

When applying the same formula to many elements, primitive arrays can reduce overhead compared to iterating over a list of objects. The JVM/JIT can sometimes **vectorize** simple loops; Java's Vector API in certain JDK versions has its own status and requirements. Never promise that simply using `int[]` guarantees CPU SIMD execution.

Actual effectiveness depends on:

- Whether data is contiguous and accessed sequentially.
- Whether `null` checks, missing-data branches, or error checks interrupt the loop.
- Whether there are random lookups, boxing, or hard-to-inline calls.
- Whether you convert back and forth between AoS and SoA on every request.
- Whether batch size is large enough to amortize dispatch overhead.
- Whether numeric types preserve precision and business rules.

Good optimization usually means **keeping data primitive throughout the compute core**, boxing only when crossing an API that requires wrappers—or building columnar data directly at ingestion. Yet if most time is spent in I/O or a database query, switching collections may yield no noticeable speedup.

### 9.3. Buffers and Off-Heap Memory

`IntBuffer` or `ByteBuffer` can fit file handling, binary protocols, and I/O; buffers may live on the heap or as *direct buffers* in memory outside the regular Java heap. You must manage lifecycle, byte order when encoding bytes, and memory ownership. **Do not assume direct buffers are faster than `int[]`** for every loop; allocation, access, and cross-region copy costs can change the outcome.

## 10. Measuring Performance Meaningfully

To compare `int[]` with `List<Integer>`, answer two separate questions:

1. **Storage cost:** memory for long-lived data, object count, heap size, and GC pressure.
2. **Compute cost:** throughput/latency for sequential reads, updates, aggregations, conversions, and output serialization.

An error-prone benchmark runs a loop a few times with `System.nanoTime()` and declares "arrays are X times faster." The JVM needs warmup; JIT can dead-code-eliminate unused computations; GC conditions, CPU scaling, and hot/cold caches add noise.

A more reliable approach:

- Use **JMH** or a JVM microbenchmark harness with warmup and multiple iterations for compute measurements. Consume results so the optimizer cannot eliminate them.
- Use sufficiently large datasets with **matching value distributions**; avoid accidentally comparing a million-element array against a list heavy in cached small integers.
- Benchmark **hot-path access** separately from **creation/boxing/conversion cost**.
- Measure **allocation rate, GC pauses, peak heap, throughput, and p95/p99 latency** on realistic workloads.
- Verify performance under the exact target JVM/JDK flags; do not extrapolate from one machine.
- Cross-check correctness: `0`, `null`, negative inputs, overflow, and element ordering must satisfy the contract.

A pipeline may run faster once data is in `int[]` yet be **slower end-to-end** if every request allocates millions of wrappers to convert back to `List<Integer>`. Evaluate total cost across boundaries, not just an isolated loop.

## 11. Common Bugs and Fixes

| Bug | Consequence | Fix |
| --- | --- | --- |
| Using `List<Integer>` while assuming elements are never `null` | `NullPointerException` on unboxing | Validate upfront, or use an explicit present/absent model. |
| Using 0 to represent unmeasured values | Cannot distinguish "out of stock" from "not measured" | Nullable at boundary or primitive array + validity bitmap. |
| Assuming `Arrays.asList(int[])` creates multiple `Integer`s | List holds one element: the entire `int[]` | Convert via `IntStream.boxed()` or a loop. |
| Using `==` to compare two `Integer`s | Reference comparison; result depends on caching | Use `equals` after `null` handling, or compare `int`s. |
| Returning internal `int[]` directly from a getter | Caller mutates data bypassing contract | Defensive copy, ownership, or read-only API. |
| Using `Collections.unmodifiableList` to "freeze" the source | Other holders can still mutate the backing list, changing the view | Create a contract-compliant snapshot. |
| Calling `List.get(i)` on a sequential-access list | Can degrade to O(N²) | Use an iterator/for-each, or choose `ArrayList`. |
| Benchmarking `int[]` and `List<Integer>` on mismatched workloads | Invalid benchmark conclusions | Use identical data, warmup, profiler, and separate cost components. |
| Replacing integer arrays with `float[]` to shrink money storage | Loss of business accuracy | Keep minor integer units or exact decimal types as required. |
| Splitting into SoA but sorting only one column | Breaks alignment across fields | Apply the same permutation and preserve row keys. |
| Assuming primitive arrays automatically use SIMD | Unverified performance expectations | Inspect JIT output, loop structure, and measure empirically. |

## 12. Storage Structure Selection Checklist

```text
Meaning of each element, valid domain, and unit of measure:
Are null/missing values allowed? Is 0 a valid value?
Average size, peak size, and growth rate:
Primary operations: sequential read, random access, add/remove, sum:
Is length fixed? Is a generic collection required?
Who owns the data? Can it be mutated through aliases?
Is a snapshot or conversion layer needed at the I/O boundary?
Expected boxing/unboxing and conversion costs:
Memory layout: AoS, SoA, typed/binary buffer, ECS:
Working set size vs. cache, latency, and throughput targets:
Are monetary exactness or overflow bounds required?
Test cases: null, zero, negative, overflow, mutating input after snapshot:
Profiling tools: JMH, allocation/heap profiler, GC logs, latency metrics:
Measurement-based decision and conditions requiring re-measurement:
```

**Hands-on Exercise.** A service receives one million inventory readings per minute. Around 5% of slots are missing, while `0` is a valid state. Design two versions: (1) `List<Integer>` with `null`; (2) `int[]` paired with `BitSet`. Define a contract for non-negative quantities, create snapshots without leaking buffers, and compare summation/present-count operations and API export. Then plan separate benchmarks for **memory footprint, conversion time, summation throughput, and GC time**. If `productId` and `priceVnd` are added, propose how to transition to SoA, preserve row indexing, and explain when batching or SIMD is likely to help.

**Conclusion:** Primitive arrays and wrapper collections are **two representation choices with distinct trade-offs**, not purely equivalent syntaxes. `List<Integer>` is convenient for many APIs and nullable values, while `int[]` fits large numeric sets, sequential access, and compute cores seeking to reduce boxing and pointer chasing. Good DOP design keeps **units, missing data, ownership, and mutation contracts** explicit before optimizing memory; real measurements decide whether to use arrays, collections, SoA, or batching.

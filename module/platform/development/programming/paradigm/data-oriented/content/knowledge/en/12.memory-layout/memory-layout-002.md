# How Object Arrays Differ from Contiguous Primitive Regions in Java

In **DATA_ORIENTED_PROGRAMMING**, two structures carrying the same business meaning can lead to very different ways for the CPU to read memory. A `Reading[]` array holds **references** to many `Reading` objects; a `float[]` or `int[]` array holds **primitive values** of elements inside the data region of that array itself. This difference directly relates to indirection count, caches, memory management, and batch processing cost.

This lesson belongs to the **Memory Layout** chapter. The goal is not to claim "objects are always slow" or "primitive arrays are always fast," but to understand storage models, identify frequent access patterns, and choose representations with clear contracts. Data-oriented thinking still prioritizes meaningful data, minimal uncontrolled mutable state, and processing separated from data sources; only when the hot path needs speed do we examine contiguous layout, locality, ECS, batching, and SIMD.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the difference between `int[]`, `Integer[]`, `Reading[]`, and a set of primitive arrays representing multiple data fields.
- Distinguish a **contiguous array of references** from whether **the referenced objects themselves are contiguous**.
- Estimate data size at the model level, recognizing the effects of headers, padding, reference sizes, and boxing without treating those numbers as universal Java specifications.
- Write a Java 17 program demonstrating both representations of the same data, converting between them, and verifying correctness.
- Analyze effects on CPU cache, TLB, GC, vectorization, and batch scans.
- Decide among AoS, SoA, flat arrays, or objects based on workload, contract clarity, and benchmarks.

## 2. One Data Row, Two Layout Styles

Suppose each measurement point has `temperature` and `humidity`. A familiar Java style:

```java
record Reading(float temperature, float humidity) {}

Reading[] readings = {
    new Reading(21.5f, 61.0f),
    new Reading(22.25f, 63.0f),
    new Reading(19.0f, 59.0f)
};
```

A `record` expresses a value with two fields; each element of `readings` is a **reference to a `Reading` object**, not two `float` numbers embedded directly inside the array slots. The references live inside the array's element region; the `Reading` objects have their own storage regions and are not guaranteed by the Java language to sit next to each other.

Another representation is two corresponding primitive arrays:

```java
float[] temperatures = {21.5f, 22.25f, 19.0f};
float[] humidities    = {61.0f, 63.0f, 59.0f};

// The i-th record is represented by:
// (temperatures[i], humidities[i])
```

Here, `float` elements are stored in the element region of the `float[]` array itself. On common JVMs like HotSpot, the element region of a primitive array is a contiguous sequence of values of the same type in memory. However, the two arrays `temperatures` and `humidities` do **not necessarily** sit right next to each other; the link between the two fields is maintained by **using the same index `i`**.

```text
Reading[] (reference array):

  readings array
  +---------+---------+---------+
  |  ref 0  |  ref 1  |  ref 2  |
  +----+----+----+----+----+----+
       |         |         |
       v         v         v
   Reading    Reading    Reading
   [t, h]     [t, h]     [t, h]
   (each object has a header and field storage)

Two float[] arrays:

  temperatures: [21.5][22.25][19.0]
  humidities:   [61.0][63.0 ][59.0]
                    same index i
```

The diagram does not depict real physical addresses. GC can move objects, and objects may happen to sit near each other at a given moment. **There is no Java contract guaranteeing that objects in `Reading[]` lie contiguously just because the references are contiguous.**

## 3. Distinguishing `int[]`, `Integer[]`, and `Object[]`

Before comparing complex data types, we must understand three commonly confused array kinds:

| Structure | Elements Actually Inside Array | Can Slots Hold `null`? | Key Observation |
| --- | --- | --- | --- |
| `int[]` | 32-bit `int` values | No | Each slot holds a primitive value directly |
| `long[]`, `double[]`, `float[]` | Primitive values of the same type | No | Numeric data with fixed element size |
| `Integer[]` | References to `Integer` | Yes | Reading a value typically requires dereferencing and unboxing |
| `Reading[]` | References to `Reading` | Yes | Objects contain fields; not embedded into array slots |
| `Object[]` | References to objects of various classes | Yes | May require type checks and dereferencing |

`ArrayList<Integer>` is a convenient collection abstraction, not equivalent to `int[]`: its common implementation uses an array of references to `Integer`, carrying boxing/unboxing and object management costs depending on the case. `Integer.valueOf` may **reuse certain cached objects**, so you must not mechanically assume *every Integer element always allocates a new object*. Nevertheless, in the type model, `Integer[]` still stores **references**, not raw `int` bits directly in each slot.

```java
int[] primitive = {1, 2, 3};
Integer[] boxed = {1, 2, 3};

int x = primitive[0]; // Read int value in the array
int y = boxed[0];     // Read reference, then unbox Integer

boxed[1] = null;      // Valid at the reference-array level
// int z = boxed[1];  // Would throw NullPointerException on unbox if run
```

The difference is not only speed: `null` can carry the meaning "no value," whereas `int[]` always has a number at every position. If missing values must be represented, you can use a **presence bitmap** alongside a numeric array, a clearly contracted sentinel, or another structure. Do not discard domain information merely to use primitive arrays.

## 4. The Java Model and JVM Implementation Details

Java specifies data types, valid indices, type safety, and array access behavior. However, the **Java Language Specification / JVM Specification does not promise a fixed header byte count or physical address for every object**. Therefore, when discussing layout, distinguish:

1. **Semantic guarantees:** `int[]` is an array of `int` values, `Reading[]` is an array of references; elements are accessed by index with bounds and type checks.
2. **Common implementation approaches:** HotSpot places primitive element regions inside the array payload, while standalone objects have headers and field regions; references may be compressed (*compressed ordinary object pointers*, often called compressed oops) depending on configuration and heap size.
3. **JIT/GC optimizations:** The JVM may use escape analysis, scalar replacement, object relocation/compaction, or loop optimizations. Having `new` in source code does not mean an object will physically exist on the heap in **every** case; however, an array actually holding observable references to many objects is a different situation from a local non-escaping object.

A hypothetical layout for a `Reading` object on a 64-bit HotSpot configuration with compressed references and 8-byte alignment might consist of:

```text
Reading object:
  object header               ~12 bytes (hypothetical)
  temperature (float)          4 bytes
  humidity (float)             4 bytes
  alignment padding            4 bytes
  ------------------------------------
  illustrative total          24 bytes
```

**The numbers above are only a hypothetical example**, not a Java contract. Header size, field ordering, alignment, reference compression, and JVM header modes can change across versions, flags, and platforms. To report the actual size of an object in a specific environment, measure with a tool suited to the running JVM and interpret results carefully.

## 5. Capacity Estimate: One Million Measurements

Take `n = 1,000,000` records, each with two `float` fields. Consider only payload and some fixed components to get a sense of order of magnitude:

| Representation | Illustrative Payload / Cost | Estimate for `n = 1,000,000` |
| --- | --- | --- |
| `float[] temperatures` + `float[] humidities` | `2 × n × 4` bytes, plus headers/alignment of 2 arrays | **8 MB** numeric payload |
| One flat `float[]` `[t0,h0,t1,h1,...]` | `2 × n × 4` bytes, plus header/alignment of 1 array | **8 MB** numeric payload |
| `Reading[]` pointing to one million objects | `n × reference size` + `n × Reading size`, plus array header | E.g., **about 28 MB** assuming 4-byte references and 24-byte objects |
| `Integer[]` instead of `int[]` | Reference array + referenced Integer objects, depending on caching and sharing | No single fixed size derived from element count |

In this table **MB** is decimal (`1 MB = 1,000,000 bytes`). The `28 MB` figure for `Reading[]` comes from assuming `4 MB` for reference slots and `24 MB` for the objects, omitting array headers, allocator metadata, and other runtime factors. Without compressed references, slots can be larger; with different headers/alignment, object sizes also differ.

Do not assume `float[]` **always** saves a fixed ratio. If each record has a string ID, optional fields, child lists, or other constraints, you must count indexes, presence bitmaps, shared objects, and conversion costs. Even so, the example shows that **one million object headers and one million references** can add substantial overhead compared to storing just a few numeric columns.

### Storage Size Differs from Access Bandwidth

Total heap bytes are only part of the story. If an algorithm only reads temperature:

- With `Reading[]`, the CPU typically must read a reference and then access the `temperature` field of the referenced object; objects may span many cache lines or memory pages.
- With `float[] temperatures`, the CPU can read temperature values sequentially, pulling in little unused `humidity` data.
- With an **interleaved** `float[]` `[t0,h0,t1,h1,...]`, data is still contiguous, but a temperature-only scan must step past the interleaved humidity slots.

For the same number of elements, the bytes loaded into cache levels and the indirection count can differ. Cache line size depends on the CPU (64 bytes is a common example); you should not predict exact cache-miss counts from a diagram alone.

## 6. Locality, Indirection, TLB, and GC

Moving from an object array to contiguous numeric data can affect multiple parts of the system:

| Mechanism | Reference Array to Objects | Contiguous Primitive Arrays |
| --- | --- | --- |
| **Indirection** | Must read reference before reading object field | Direct element read by index offset in the array |
| **Spatial locality** | References are adjacent, but objects may be scattered | Elements of the same array lie consecutively in array payload on common JVMs |
| **CPU cache** | May pull in headers and unneeded object fields | Can focus on frequently used values |
| **TLB** | Data scattered across many pages can enlarge touched page set | Sequential access can reuse page translations better |
| **GC** | Many objects to manage and references to trace | Fewer objects for the same numeric payload; primitive arrays contain no element references |
| **Vectorization** | Pointer accesses and null checks can complicate loops | Uniform numeric types and layout are often friendlier to auto-vectorization |

These are **opportunities for improvement**, not unconditional conclusions. If an algorithm typically uses **all fields** of each object and record counts are small, the object model may fit well and the cost of converting data to columns may not pay off. The JVM also has many optimizations like inlining, escape analysis, and hardware-level prefetching; measured performance depends on loop structure, JVM version, data, and processor.

**Reminder on TLB:** The TLB caches **virtual-to-physical address translations**, while the data cache holds **data**. Touching many pages can put pressure on the TLB, though a TLB miss differs from a page fault. A large `float[]` still spans many pages; the benefit comes from **access pattern and reuse**, not from "primitive arrays not using the TLB."

## 7. Java 17: Two Representations, One Transformation

The following complete example can be placed in `MemoryLayoutDemo.java` and run on **Java 17 or later**. It illustrates the same set of measurements in two forms:

1. `Reading[]`: an array of references to `record`s with two primitive fields.
2. `Columns`: an object managing two separate `float[]` arrays using the same index.

We will sum temperatures and produce a doubled-temperature version **without modifying the old snapshot**. The example prioritizes correctness and data contracts; it is **not a benchmark**.

```java
import java.util.Objects;

public class MemoryLayoutDemo {
    record Reading(float temperature, float humidity) {}

    static double sumFromRecords(Reading[] rows) {
        Objects.requireNonNull(rows, "rows");
        double sum = 0.0;
        for (Reading row : rows) {
            if (row == null) {
                throw new IllegalArgumentException("row must not be null");
            }
            sum += row.temperature();
        }
        return sum;
    }

    static final class Columns {
        private final float[] temperatures;
        private final float[] humidities;

        // Accepts only fresh arrays or internal arrays shared read-only.
        private Columns(float[] temperatures, float[] humidities) {
            if (temperatures.length != humidities.length) {
                throw new IllegalArgumentException("Mismatched column lengths");
            }
            this.temperatures = temperatures;
            this.humidities = humidities;
        }

        static Columns fromRecords(Reading[] rows) {
            Objects.requireNonNull(rows, "rows");
            float[] t = new float[rows.length];
            float[] h = new float[rows.length];

            for (int i = 0; i < rows.length; i++) {
                Reading row = Objects.requireNonNull(rows[i], "row");
                t[i] = row.temperature();
                h[i] = row.humidity();
            }
            // t and h are freshly created, with no writable alias from caller.
            return new Columns(t, h);
        }

        int size() {
            return temperatures.length;
        }

        double sumTemperatures() {
            double sum = 0.0;
            for (int i = 0; i < temperatures.length; i++) {
                sum += temperatures[i];
            }
            return sum;
        }

        Columns scaledTemperatures(float factor) {
            if (!Float.isFinite(factor)) {
                throw new IllegalArgumentException("Invalid factor");
            }

            float[] next = temperatures.clone();
            for (int i = 0; i < temperatures.length; i++) {
                float value = temperatures[i] * factor;
                if (!Float.isFinite(value)) {
                    throw new IllegalArgumentException("Non-finite result");
                }
                next[i] = value;
            }

            // Share internal humidity column: no method mutates this column
            // and no writable array is exposed externally.
            return new Columns(next, humidities);
        }

        float[] temperatureCopy() {
            return temperatures.clone(); // copy-out, does not expose backing buffer
        }
    }

    public static void main(String[] args) {
        Reading[] rows = {
            new Reading(21.5f, 61.0f),
            new Reading(22.25f, 63.0f),
            new Reading(19.0f, 59.0f)
        };

        Columns columns = Columns.fromRecords(rows);
        System.out.println(sumFromRecords(rows));   // 62.75
        System.out.println(columns.sumTemperatures()); // 62.75

        Columns doubled = columns.scaledTemperatures(2.0f);
        System.out.println(doubled.sumTemperatures()); // 125.5
        System.out.println(columns.sumTemperatures()); // 62.75

        // Mutating the original reference array does not mutate the Columns snapshot.
        rows[0] = new Reading(50.0f, 61.0f);
        System.out.println(columns.sumTemperatures()); // 62.75

        // Mutating the output copy does not affect Columns either.
        float[] exposedCopy = columns.temperatureCopy();
        exposedCopy[0] = 999.0f;
        System.out.println(columns.sumTemperatures()); // 62.75
    }
}
```

### Contracts and Limitations of the Example

- `record Reading` has primitive fields and provides no mutating methods, yet **the `Reading[]` array itself is still mutable**: the caller can replace elements or assign `null`.
- `Columns.fromRecords` allocates two new arrays and takes ownership of them. The `Columns` object exposes no mutators; `temperatureCopy()` returns a defensive copy.
- `scaledTemperatures` recreates only the changed column, **safely sharing the unchanged humidity column**. This is a simple form of structural sharing; do not do this if another place is allowed to mutate `humidities`.
- The example does not validate temperature and humidity ranges per device requirements; real systems must specify bounds, units, `NaN`/`Infinity` handling, and untrusted-input decoding steps.
- Using `double` to accumulate `float` values reduces some rounding error compared to accumulating directly in `float`, but **does not turn floating-point summation into exact arithmetic**. Choosing a different summation order or applying SIMD may yield different rounding results.

**Do not infer speed results** from a three-element example. Both loops have different costs, and only a sufficiently large, valid benchmark shows real-world benefits.

## 8. AoS, SoA, and Interleaved Flat Layouts

Data-layout terms that frequently appear in data-oriented programming:

| Form | Java Example | Common Advantages | Trade-offs |
| --- | --- | --- | --- |
| **AoS - Array of Structures** (conceptual) | `Reading[]` | Each record has named fields and its own contract | In Java this is usually an array of **object references**, not inline structs like some other languages |
| **SoA - Structure of Arrays** | `float[] temperatures`, `float[] humidities` | Sequential scan of a single numeric field, avoids loading unneeded fields | Must keep lengths synchronized, aligned indices, and insert/delete rules |
| **Interleaved flat array** | `float[] interleaved = {t0,h0,t1,h1,...}` | One contiguous numeric buffer; can be handy when processing all fields of a record together | Scanning one field requires striding; access API is less self-describing |

### A Flat Array Is Not the Same as Many Objects

```java
float[] interleaved = {
    21.5f, 61.0f,
    22.25f, 63.0f,
    19.0f, 59.0f
};

int fieldCount = 2;
for (int i = 0; i < interleaved.length / fieldCount; i++) {
    float temperature = interleaved[2 * i];
    float humidity = interleaved[2 * i + 1];
    System.out.println(temperature + " / " + humidity);
}
```

On HotSpot, this array's payload is a contiguous sequence of `float`s. We save `Reading` objects, but must control **field count per record**, offset arithmetic, and schema consistency. If optional fields are added or formats evolve by version, scattering `2*i + 1` indexing everywhere is error-prone; use accessor functions, wrapper types, and contract tests.

### What When Accessing All Fields?

If each step needs both `temperature` **and** `humidity` of the same record, an interleaved flat array can help because the two numbers sit close together. If reading only `temperature`, SoA with a separate temperature column avoids loading unneeded humidity. If logic handles many complex fields (strings, multi-variant states, nested lists), an object model keeps code readable and converting to primitive arrays may yield no benefit.

There is no single best layout strategy for **every operation**. You can store the domain model as understandable objects and **convert only the computation block** to numeric arrays when measurements show the conversion pays off.

## 9. Java `int[][]` Differs from a Flat Matrix

Another misconception is that `int[][]` or `double[][]` automatically creates one contiguous rectangular block like a C matrix `int rows[R][C]`. In Java, `int[][]` is **an array of references to `int[]` arrays**; each row is a separate array, can have different lengths, and can be `null`.

```java
int[][] jagged = {
    {1, 2, 3},
    {4},
    {5, 6}
};

System.out.println(jagged[0].length); // 3
System.out.println(jagged[1].length); // 1
```

If you need a `rows × cols` rectangular matrix stored in **a single primitive array**, you can use *row-major* mapping:

```java
int rows = 3;
int cols = 4;
double[] matrix = new double[Math.multiplyExact(rows, cols)];

// Row r, column c is stored at offset r * cols + c.
int r = 1;
int c = 2;
matrix[r * cols + c] = 7.5;
System.out.println(matrix[6]); // 7.5
```

The code assumes `0 ≤ r < rows` and `0 ≤ c < cols`; indices must be validated when coming from external data. `Math.multiplyExact` detects integer overflow when computing size, though allocation size limits still need system-level management. A flat matrix favors sequential row scans; column scans may need **blocking/tiling** to improve locality.

## 10. Ownership and Data Transformation Contracts

Switching from objects to primitive arrays is a storage change; **it does not allow bypassing data contracts**. For example, two columns:

```text
temperatures[i] and humidities[i] belong to the same i-th record.
0 <= i < count.
Both columns always have count valid elements.
```

If a function removes `temperatures[10]` without removing the corresponding element in `humidities`, the system pairs the wrong two values. In systems with IDs, you need a stable ID-to-index mapping or an index update/invalidation policy; **matching array positions do not automatically confer domain identity**.

One design approach:

1. **Ingestion boundary:** decode `unknown`/JSON input, check types, units, IDs, and value ranges.
2. **Convert to numeric snapshot:** allocate primitive arrays per schema, keeping ownership in one place. If fields can be missing, define an explicit policy (bitmap or another type).
3. **Pure or contracted in-place transforms:** a summing function only reads; a batch update function only writes to a buffer exclusively owned by that step.
4. **Return boundary:** publish results with defined order, version, and meaning; do not return internal mutable buffers if immutable snapshots are promised.

```mermaid
flowchart LR
    A["JSON / domain objects"] --> B["Decode + contract validation"]
    B --> C["Primitive array snapshot"]
    C --> D["Loop / batch"]
    D --> E["Contracted result"]
    E --> F["API / storage / report"]
```

Treat conversion cost as part of the pipeline. If input is already a set of primitive arrays with clear ownership, do not build millions of objects just to pass an API layer and split them apart again. Conversely, if the API needs rich domain objects and data volume is small, using objects directly can be simpler.

### Immutable Structures and Local Allocation

There is no conflict between **preserving an immutable contract** and **using mutable arrays inside one computation step**. For example, `Columns.fromRecords` allocates local buffers, populates elements, and returns an API-read-only snapshot. What matters is that **no writable alias** escapes to alter state after publication. On ultra-hot paths, buffer ownership can also be transferred from step to step under an explicit protocol to avoid copying.

## 11. Batching, ECS, and SIMD: Advantages Tied to Access Patterns

### Batch Processing

If you need to sum temperatures for one million measurements, a loop over `float[] temperatures` traverses values of the same type in address order, typically favoring prefetching and keeping useful data in cache. If every record also hits the network or database, I/O cost can dwarf any layout difference; separate I/O from compute before measuring.

### Entity Component System (ECS)

In an ECS, entities have components such as `Position`, `Velocity`, and `Health`. A system updating only positions from velocities can benefit when those two component sets are laid out as numeric arrays or contiguous data groups suited to the loop. However, ECS must also solve **entity ID ↔ data slot relationships**, adding/removing components, archetypes, multi-system access, and synchronization conditions. You cannot simply replace `Entity[]` with `float[]` and call it an ECS.

### SIMD and Vectorization

An operation `result[i] = a[i] + b[i]` on homogeneous numeric arrays may suit the JVM or a vector library to process multiple elements per instruction on supporting hardware. Yet contiguous arrays **do not guarantee** the JIT will vectorize:

- Complex branching, missing data, loop-carried dependencies, and exception handling can limit optimization.
- Some APIs use the Vector API on suitable JDKs, though version, module status, and platform must be checked at deployment; do not assume it is a default feature of every Java environment.
- Vectorization or changing floating-point addition order can alter **rounding error**. Check allowable error tolerances per your arithmetic contract.

### Off-Heap Memory

`ByteBuffer.allocateDirect` and off-heap memory APIs in appropriate JDK versions are alternatives when interacting with I/O/native code or controlling byte layout. They are **not free replacements** for every `float[]`: they bring lifecycle management, ownership, byte order, offset checks, and potentially different access costs. Introduce these options only when real requirements prove the benefit; an on-heap `float[]` is already a contiguous numeric payload region on common JVMs.

## 12. Measuring Performance Reliably

Do not compare `Reading[]` and `float[]` by running a loop once and printing `System.nanoTime()`. The JVM has JIT, GC, initialization optimizations, warm-up, and OS noise. A sound benchmark needs:

1. **Same business computation:** e.g., summing temperature over the same `n` records, with the same NaN rules and summation order.
2. **Separate conversion time from processing time:** if every request starts with `Reading[]`, converting to SoA has a cost; measure the whole path, not only the post-conversion loop.
3. **Representative data:** small/medium/large sizes, realistic field access frequencies, `null` density if applicable, distribution, and snapshot reuse rates.
4. **Sufficient iterations and JIT warm-up:** use a Java benchmark framework such as **JMH** when possible; avoid drawing conclusions from single runs.
5. **Prevent dead-code elimination:** ensure results are consumed/verified so the compiler does not eliminate computations that do not affect output.
6. **Measure multiple metrics:** throughput, latency, allocated bytes, GC count/pauses, post-GC heap usage, CPU cache misses, and TLB-related counters if supported by tools/platform.
7. **Specify JVM configuration:** JDK version, garbage collector, heap size, compressed oops, thread count, CPU architecture, and flags affecting results.

Test at least three workloads:

| Workload | Question to Test |
| --- | --- |
| **Read one field only** | Does SoA reduce unnecessary data reads and improve locality? |
| **Read all fields** | Is an interleaved flat structure or objects better when all data is used? |
| **Update and add/remove records** | Does the cost of keeping multiple columns synchronized, allocations, and GC outweigh scan benefits? |

If scanning the dataset is not on the hot path (e.g., only a few hundred records per hour), SoA's development cost and maintenance complexity may not be worthwhile. If a query scans millions of records many times per second, differences in dereferencing and locality can be significant, though measurements are still needed.

## 13. Common Mistakes

1. **Thinking `Reading[]` places `Reading`s next to each other:** the array holds contiguous **references**; it does not guarantee objects sit adjacent.
2. **Thinking Java objects have fixed sizes across JVMs:** headers, alignment, reference compression, and GC strategies vary by platform/config.
3. **Using `Integer[]` thinking you used a primitive array:** `Integer` is a wrapper; unboxing and `null` possibility change both cost and semantics.
4. **Treating `int[][]` as a flat matrix:** each row is a separate `int[]`; rows may not even have equal lengths.
5. **Counting bytes while ignoring access patterns:** a contiguous array can still be slow if the algorithm accesses randomly or pulls in many unneeded fields.
6. **Converting AoS to SoA and failing to keep indices aligned:** column drift corrupts data even when every individual array remains valid.
7. **Dropping `null` and optional fields without changing the contract:** primitive arrays cannot store `null`, so a meaningful alternative representation is required.
8. **Believing the JIT always vectorizes primitive arrays:** results depend on loops, numeric types, JVM, and CPU; measure it.
9. **Copying arrays at every stage and benchmarking only the final calculation:** conversion/allocation costs can wipe out gains.
10. **Optimizing layout while exposing internal mutable arrays:** breaking immutability and ownership makes systems hard to test, especially when multiple steps share data.
11. **Assuming `new record(...)` always has identical heap cost everywhere:** escape analysis and JVM optimizations can alter actual allocations.
12. **Equating cache misses, TLB misses, and page faults:** these are distinct mechanisms; measure the real bottleneck.

## 14. Applied Exercises

A simulation platform has **2 million entities**. Each entity has `entityId`, coordinates `x`, `y`, velocities `vx`, `vy`, and an active status. Most runtime is spent computing `x += vx * dt`, `y += vy * dt` on active entities. An admin UI still needs to read full individual records.

1. Design an object-oriented model with `Entity[]` (or `record[]` when read-only) and an SoA data model with numeric arrays. Clearly describe how `entityId` maps to an index.
2. With `x`, `y`, `vx`, `vy` as `float`, calculate the minimum payload of the four columns for 2 million entities. Compare with the `Entity[]` model's size using **explicitly stated reference/object size assumptions** rather than asserting absolute measurements.
3. If active status is represented by a `boolean[]` or bitmap, explain how to ensure proper entity filtering. Never silently use `0` as a missing coordinate value when `0` is a valid position.
4. Write an `updatePositions` function scanning columns in batches, updating only active entities. Specify whether the API mutates input arrays or returns a new snapshot; test that columns never go out of index alignment.
5. Describe how to export an `EntityView` for the UI from SoA without exposing internal mutable buffers. Identify which conversions must be included in total request time.
6. Design a benchmark comparing full scans, single-field scans, and entity add/remove for AoS/SoA/flat arrays. State the effects of JIT, cache, GC, thread count, and SIMD usage.
7. For a few thousand small records instead of millions of entities, would you still choose SoA? Justify your decision based on API clarity and maintenance cost.

**Calculation hint:** four `float[]` columns of 2,000,000 elements each have `4 × 2,000,000 × 4 = 32,000,000` bytes (**32 MB** numeric payload), excluding headers, ID data, active bitmap, and indexes. Using `long[]` for IDs adds `2,000,000 × 8 = 16,000,000` bytes of payload. This is an element calculation, not an actual heap size measurement.

**Remember:** in Java, `T[]` where `T` is a class/record typically stores **object references**, while `int[]`, `float[]`, `double[]` store **primitive values inside the array's payload**. Choose among object arrays, SoA, and flat arrays based on data contracts, access patterns, and measured costs; never trade consistency just to save bytes. On hot computation paths, locality and batch/SIMD capability can matter, yet correctness and data ownership remain the foundation.

# Object Layout and JVM-Configuration-Dependent Factors

> **Chapter:** Java and JVM  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Topic:** From language-level Java objects to heap representation: headers, data fields, references, alignment, padding, arrays, compressed references, and differences across JVMs, releases, and configurations.  
> **Guiding principle:** Never turn an object size observed on one machine into a Java guarantee across all machines.

In Java, defining a class looks simple:

```java
final class Particle {
    int id;
    float x;
    float y;
    float vx;
    float vy;
    boolean active;
}
```

From a business perspective, each `Particle` has an ID, four floats, and a flag. Adding up familiar primitive data sizes gives \(4+4\times4+1=21\) bytes for the fields. Can we conclude one million `Particle` instances occupy roughly 21 MB?

**No.** A typical Java class instance on the heap also carries runtime metadata, alignment rules, and padding, and may be accessed via one or more **references** held in other objects. A `Particle[]` is not automatically an inline sequence of `Particle`s: it is usually an **array of references** to separate instances. This representation choice alone impacts memory traffic, cache scanning, allocation pressure, and GC.

Furthermore, exact byte counts for object headers or references are **not fixed by the Java Language Specification**. They vary by JVM implementation (e.g., HotSpot vs. other JVMs), 32/64-bit architecture, compressed object pointer and class pointer settings, alignment, header format, GC mode, or JIT optimizations. Some JVMs and releases support **compact object headers**, rendering classic 8-byte mark + 4-byte class-pointer diagrams inaccurate as universal formulas.

This lesson helps you **model costs**, **measure on real runtimes**, and **decide when to keep a clear object model versus moving a hot kernel to primitive arrays/SoA, chunks, or batches**. **Data-Oriented Programming (DOP)** does not ban objects; it chooses representations with clear contracts, lifecycles, ownership, and costs matched to the workload.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **logical values**, **object instances**, **object references**, **array objects**, and **primitive payloads** in Java.
2. Explain the roles of **object headers**, instance fields, field offsets, **padding**, and object alignment.
3. Describe common HotSpot settings: 32-bit/64-bit, **compressed ordinary object pointers (compressed oops)**, **compressed class pointers**, **compact headers**, and alignment.
4. Use the illustrative model `alignUp(header + field bytes + padding, alignment)` to **estimate**, while stating the model's limits.
5. Distinguish **shallow size**, **reachable graph footprint**, **retained size**, array size, allocation rate, and committed heap.
6. Compare `Particle[]` / `ArrayList<Particle>` against **SoA** primitive arrays, including ID mapping, synchronized updates, and GC costs.
7. Identify overhead from boxing, collections, `String`, object graphs, nested arrays, and native/off-heap memory.
8. Understand why **escape analysis, scalar replacement, JIT, and GC** can cause actual allocated object counts to differ from `new` sites in source.
9. Use **Java Object Layout (JOL)** and profiling tools on the target JVM to inspect rather than guess.
10. Select representations based on correctness, locality, vectorization potential, conversion costs, and end-to-end benchmarks.

## 2. A Java Object Is a Language Concept, Not a Fixed C Struct

Java specifies the semantics of classes, fields, references, arrays, and access lifecycles. Java **does not guarantee** that two fields lie adjacent in declaration order or that an instance always occupies a specific byte count.

Consider:

```java
final class Coordinate {
    int x;
    int y;
}

Coordinate point = new Coordinate();
point.x = 10;
point.y = 20;
```

At the language level:

- `point` is a **reference** to a `Coordinate` instance, or `null`.
- `x` and `y` are two `int` fields belonging to that instance.
- Two variables can point to the same instance; mutating through one reference is observable through the other absent synchronization issues.
- The garbage collector manages objects reachable through reference graphs once they are no longer needed, depending on implementation.

At runtime, the JVM may use a heap region containing a header, fields, and padding. Yet it also remains free to optimize allocations or internal representations as long as observable program semantics hold.

### 2.1. Conceptual Mental Model of a Regular Instance

```text
Typical Java object, CONCEPTUAL diagram:

+-------------------------------+
| Header / runtime metadata     |
+-------------------------------+
| Instance data fields          |
| (may reorder / pack / pad)    |
+-------------------------------+
| Alignment padding             |
+-------------------------------+

Another object holding a reference:
+-----------+
| Reference | ───────────→ instance above
+-----------+
```

Boxes in this diagram **do not represent standardized byte counts**. Headers can consist of multiple parts, can be compressed, and runtime metadata management need not match diagrams found online.

### 2.2. Components You Must NOT Mechanically Add

- **Local variables** holding references are not fields inside objects; the JIT may place them in registers or stack slots per implementation.
- **Static fields** belong to the class, not inside every instance in Java's model.
- **Method bytecode/vtables/class metadata** are not copied in full into every instance.
- **References to other objects** store only the reference value inside the instance; the referenced object's payload resides in its own object.
- **Identity hash codes** do not mean every object carries an extra programmer-visible Java field.

## 3. What Is an Object Header Used For?

In some traditional HotSpot configurations, a regular object header can be conceptualized in two parts:

1. A **mark word** storing runtime state tied to identity, locking, GC, or equivalent mechanism-specific metadata.
2. Information identifying the instance's **class/type metadata**, often called a **klass pointer** in HotSpot terminology.

Illustrative example of a 64-bit HotSpot VM with compressed class pointers and classic headers:

```text
Assumed offsets:
  0..7    mark word:      8 bytes
  8..11   klass pointer:  4 bytes (compressed)
  12..    instance fields
```

Under those specific conditions, a **12-byte header** is a helpful starting assumption. However, **do not treat it as truth across all JVMs**.

### 3.1. Header Variants

Headers vary due to:

- Different JVM/VM implementations.
- Classic headers vs. **compact object headers** supported/enabled in a given runtime.
- Compressed vs. uncompressed class pointers.
- Architecture and alignment rules.
- Runtime, locking, or collector changes across releases.

A runtime may encode class and status metadata in a different header layout where the "8 mark + 4 klass" formula no longer applies.

### 3.2. Class Metadata Differs from Instance Payload

Two million `Particle` instances of the same class do not mean two million copies of all `Particle` methods and bytecode. The JVM maintains class metadata separately, while instances carry just enough information to identify their type per runtime mechanisms.

This matters when estimating overhead: **per-object headers** may multiply by \(N\), whereas **class metadata** is not multiplied like a full method table per object.

### 3.3. Do Not Use `System.identityHashCode()` to Infer Layout

`System.identityHashCode(object)` returns an identity hash per Java's contract, not a normalized heap address or field offset. HotSpot/GCs manage identity hashes in various ways. Using this hash to infer "where an object sits in RAM" is wrong.

## 4. Primitive Fields: Value Width Alone Does Not Determine Instance Size

Primitive types have value semantics:

| Java Type | Typical Semantic Width | Layout Notes |
| --- | ---: | --- |
| `byte` | 8 bits | One value; field may incur padding inside container |
| `short` | 16 bits | Has runtime alignment requirements |
| `char` | 16 bits | UTF-16 code unit, not necessarily a full Unicode character |
| `int` | 32 bits | 4-byte data |
| `long` | 64 bits | 8-byte data |
| `float` | 32 bits | IEEE 754 single-precision |
| `double` | 64 bits | IEEE 754 double-precision |
| `boolean` | Only `true/false` in Java | Heap field/array size is an implementation detail; do not assume "1 bit" universally |

This table lists **value widths**, not the total size of every object holding that type. An instance with a single `boolean` can be substantially larger than one byte due to headers and alignment.

### 4.1. Field Ordering and Padding

Suppose:

```java
final class Example {
    byte flag;
    long timestamp;
    int count;
}
```

Never write a single rigid formula:

```text
header + byte + long + int
= header + 13 bytes
```

and claim that is the true object size. The runtime may reorder offsets to satisfy `long` alignment, pack smaller fields into gaps, or change layout rules across versions.

**Field declaration order is not a Java offset contract.** Exact layout is known only from the **actual running runtime**, and even layout-tool output is an implementation observation rather than a cross-JVM standard.

### 4.2. Inheritance Also Affects Layout

```java
class Base {
    long id;
}

final class Derived extends Base {
    byte state;
    int counter;
}
```

A `Derived` instance holds inherited instance state plus state declared in the subclass. HotSpot applies specific ordering and padding rules to inherited fields, so portable offsets cannot be deduced from source code alone.

Furthermore, **changing class structure** changes layout. That is why field offsets must never be treated as an API or stable identifier.

## 5. Alignment and Padding: Why Odd Byte Totals Round Up

Heap objects typically have alignment requirements in fixed units. Let:

- \(H\): header bytes under the configuration considered.
- \(D\): field payload, including any internal gaps from field placement.
- \(A\): object alignment in bytes.
- \(\operatorname{alignUp}(n,A)\): rounding \(n\) up to a multiple of \(A\).

Estimation model:

\[
\operatorname{size}_{\mathrm{object}}
\approx \operatorname{alignUp}(H+D,A)
\]

where:

\[
\operatorname{alignUp}(n,A)
=
A\cdot\left\lceil\frac{n}{A}\right\rceil.
\]

The **"approximately"** is deliberate: you must verify actual field layout, header format, alignment, and runtime specifics. This is not how Java defines `sizeof`.

### 5.1. Illustrative Example with 8-Byte Alignment

Assume **strictly for illustration**:

- Header \(H=12\) bytes.
- 21 bytes of field payload arranged in an assumed layout with no extra internal gaps.
- Object alignment \(A=8\) bytes.

Then:

\[
12+21=33\ \text{bytes}
\]

\[
\operatorname{alignUp}(33,8)=40\ \text{bytes}.
\]

**40 bytes is the result of assumptions**, not proof that every HotSpot JVM stores `Particle` in 40 bytes.

If \(A=16\) with everything else unchanged:

\[
\operatorname{alignUp}(33,16)=48\ \text{bytes}.
\]

Across one million instances, changing only this rounding shifts the assumed instance footprint from 40 MB to 48 MB.

### 5.2. Never Assume "Larger Alignment Is Always Faster"

Larger alignment can aid certain addressing/CPU strategies, yet increases padding on small objects. It also interacts with compressed references and addressable heap limits.

**Measure overall impact** on real workloads; blindly increasing alignment can waste RAM and hurt cache locality.

## 6. 32-Bit, 64-Bit, and Reference Width

A JVM on a 64-bit platform **is not forced to use 8-byte Java references in every configuration**. Many 64-bit HotSpot configurations can use **compressed ordinary object pointers**, commonly called **compressed oops**, making many reference fields and `Object[]` slots narrower than native 64-bit pointers.

Conceptual diagram:

```text
Reference field in an object / Object[] element:

Configuration A:
  [4-byte reference (compressed)]

Configuration B:
  [8-byte reference (uncompressed)]
```

A compressed oop is an **encoded/decoded address representation governed by runtime rules**, not inlining the target object. It still points to a separate object.

### 6.1. Heap Size and Object Alignment Affect Compression

Whether compressed oops are active can depend on:

- Heap limit and address space selected by the JVM.
- Object alignment and bits available for encoded addressing.
- HotSpot version and heap management strategy.
- Flags and runtime ergonomics.
- Collector and associated implementation constraints.

Literature often cites **around 32 GiB** as a common illustrative threshold for a particular combination of address compression and alignment, yet **this must not be treated as a fixed limit across all JVMs and releases**. Real conditions can differ.

### 6.2. Compressed Class Pointers Differ from Compressed Oops

- **Compressed oops:** concerns regular object references in object fields or reference array slots.
- **Compressed class pointers:** concerns representing class metadata pointers inside headers in supporting modes.

These are distinct concepts with separate configurations and conditions. Some **compact header** formats encode type information in ways that cannot even be described simply as a standalone 4-byte compressed klass pointer.

### 6.3. `long` Does Not Shrink Under Compressed Oops

`long` remains a 64-bit integer value; compressed oops do not make `long` 32 bits. Similarly, `int[]` holds primitive elements, not "compressed object references." When calculating footprint, separate **primitive payloads** from **reference slots**.

## 7. Compact Object Headers and Version Dependence

Classic JVM diagrams often use 12- or 16-byte headers as examples for 64-bit HotSpot setups. However, newer JVM lines and releases support **compact object headers**, which can reduce header bytes for many objects by changing how metadata is encoded.

Crucially:

1. **Compact headers are not a Java language guarantee**.
2. Support, default status, controlling flags, and layout format vary across JDK versions and distributions.
3. Compatibility with compiler/JIT, locking, GC, and runtime requirements must be checked.
4. Outcomes depend on the **actual process flags**, not merely which JDK version is installed.
5. Object-size formulas from older articles should be re-verified on the target runtime.

Never cite a release-specific flag and claim "all modern JVMs" support or enable that feature. **Proper practice is recording both JVM version and effective runtime flags when measuring.**

## 8. Java Arrays Are Objects with Their Own Headers

A primitive array like `int[]` is an **array object**, typically containing:

- Runtime header and type information.
- **Array length** (`length`) per runtime representation.
- Primitive elements stored in a logically contiguous array storage region.
- Possible padding/alignment.

Example:

```java
int[] ids = new int[1_000_000];
long[] timestamps = new long[1_000_000];
boolean[] active = new boolean[1_000_000];
```

In terms of semantic payload:

- `ids`: \(N\times4\) bytes of `int` values.
- `timestamps`: \(N\times8\) bytes of `long` values.
- `active`: \(N\) boolean values; array storage is an implementation detail—some HotSpot setups use roughly 1 byte per element rather than 1 bit.

All three also have **array headers and padding**. For huge arrays, fixed header overhead is negligible relative to \(N\) elements; for millions of tiny few-element arrays, headers can dominate.

### 8.1. Illustrative Example with a 16-Byte Array Header

In **one illustrative configuration** with a 16-byte array header and 8-byte alignment:

\[
\operatorname{size}(\texttt{int[N]})
\approx
\operatorname{alignUp}(16+4N,8).
\]

For \(N=10\):

\[
16+4\times 10=56\ \text{bytes}.
\]

For \(N=11\):

\[
16+4\times11=60
\Rightarrow
\operatorname{alignUp}(60,8)=64\ \text{bytes}.
\]

This is only a model to verify with JOL or measurements on the target runtime.

### 8.2. `Object[]` Holds References, Not Inline Instances

```java
Coordinate[] points = new Coordinate[3];
points[0] = new Coordinate();
points[1] = new Coordinate();
points[2] = new Coordinate();
```

Diagram:

```text
Coordinate[] array:
+---------+------+------+------+
| header  | ref0 | ref1 | ref2 |
+---------+--+---+--+---+--+---+
             |      |      |
             v      v      v
           [C0]   [C1]   [C2]
            ^       ^      ^
       separate heap object instances
```

A `Coordinate[]` can hold `null` slots; reference slots still belong to the array. If multiple slots point to the same object, that object's payload **is not multiplied** just because multiple references exist.

### 8.3. Java Multidimensional Arrays Are Arrays of Arrays

```java
int[][] matrix = new int[1000][1000];
```

This is not necessarily a single contiguous allocation containing one million `int`s. Java represents `int[][]` as an array of references to row `int[]` arrays, which may even differ in length:

```java
int[][] ragged = new int[3][];
ragged[0] = new int[2];
ragged[1] = new int[0];
ragged[2] = new int[7];
```

If a kernel scans an entire matrix sequentially, a flat `int[]` indexed by `row * width + col` can reduce object/header counts and indirection. However, it requires explicit contracts for stride, dimensions, index overflow, row/column order, and bounds checks.

## 9. Shallow Size, Graph Footprint, and Retained Size Are Not the Same

These three concepts are frequently conflated when discussing object layout.

### 9.1. Shallow Size

**Shallow size** is the size of a single object instance itself under the JVM/measurement tool, **excluding payloads of referenced objects**.

```java
final class Customer {
    long id;
    String name;
}
```

`Customer`'s shallow size covers its header plus its `id` and `name` (reference) fields. It **does not include the `String`'s `char`/`byte` backing array** or other reachable objects.

### 9.2. Reachable Graph Footprint

The **graph footprint** of a root is the sum of distinct objects reachable from that root under a given measurement rule. For `Customer`, the graph may include `Customer`, `String`, and the `String`'s backing storage. When two `Customer`s share the same `String`, that `String` object should be counted **once** in the union graph.

### 9.3. Retained Size

**Retained size** in heap analysis typically denotes how much memory would become reclaimable if an object or root group stopped retaining its subgraph, considering dominator/liveness relationships. Because an object can be reachable from multiple paths, **graph footprint does not always equal retained size**.

Example:

```text
Root A ──→ Customer 1 ──→ SharedString
Root B ──→ Customer 2 ──→ SharedString
```

Dropping `Customer 1` will not allow GC to reclaim `SharedString`, because `Customer 2` still retains it.

### 9.4. Heap Used, Committed, and RSS

- **Heap used:** heap currently considered in use by the JVM at the moment of observation, tool-dependent.
- **Heap committed:** heap space committed/reserved by the JVM within runtime limits; typically greater than or equal to used.
- **Maximum heap:** configured/ergonomic ceiling; does not mean all of it is allocated or touched.
- **RSS / process memory:** includes regions outside the Java heap such as code cache, thread stacks, native allocations, metaspace, and buffers depending on implementation.

Never use `Runtime.totalMemory() - Runtime.freeMemory()` to deduce a small object's exact size, as GC timing, TLABs, JIT, and unrelated allocations skew observations.

## 10. Why Can One Million Small Objects Strain RAM and Cache?

With one million `Particle`s, assume each object has a shallow size of **40 bytes** on a specific configuration, and `Particle[]` uses **4-byte** reference slots:

- Instance payloads/headers/padding: \(1{,}000{,}000\times40=40\,000\,000\) bytes.
- Reference slots in the array: \(1{,}000{,}000\times4=4\,000\,000\) bytes.
- Array header and other overheads: extra.

Roughly **44 MB decimal**, excluding `ArrayList` wrappers, spare capacity, GC metadata, fields pointing to other objects, fragmentation, or other objects.

This figure **is not an observed measurement across every JVM**. It illustrates why 19 bytes of per-object overhead on top of a 21-byte payload becomes substantial when \(N\) is large.

### 10.1. Having Enough RAM Does Not Mean Efficient Caching

`Particle[]` stores references contiguously, yet the instances themselves may reside in scattered heap locations:

```text
Particle[]: [ref0][ref1][ref2][ref3] ...
               |     |     |     |
               v     v     v     v
Heap:         P0     P3   ...    P1    P2
```

A system reading only `x` and `vx` must:

1. Read the reference slot from the array.
2. Locate the object via that reference.
3. Read fields in the instance, potentially pulling headers and unused fields into cache lines.

If instances happen to sit near one another, hardware prefetching may perform well; if scattered, cache/TLB misses can rise. **Do not claim every `Particle[]` is always scattered or slow**; measure empirically.

### 10.2. GC Also Performs Graph-Related Work

One million objects means many units for GC to track, traverse, or relocate depending on the collector and optimizations. Primitive arrays usually reduce object-graph nodes, though huge arrays also trigger distinct GC policies. Never assume "huge arrays always help GC" under every collector.

## 11. Data-Oriented Layout: From Array of Objects to Structure of Arrays

We use the exact same logical data:

```text
Particle:
  id: int
  x, y, vx, vy: float
  active: boolean
```

### 11.1. Array of Objects (AoO, Conceptually Similar to AoS Without Inlining)

```java
final class Particle {
    final int id;
    float x;
    float y;
    final float vx;
    final float vy;
    final boolean active;

    Particle(
        int id,
        float x,
        float y,
        float vx,
        float vy,
        boolean active
    ) {
        this.id = id;
        this.x = x;
        this.y = y;
        this.vx = vx;
        this.vy = vy;
        this.active = active;
    }
}

static void stepObjects(
    Particle[] particles,
    float dt
) {
    for (Particle p : particles) {
        if (!p.active) continue;

        p.x += p.vx * dt;
        p.y += p.vy * dt;
    }
}
```

A `Particle[]` is an **array of references to objects**, not a C struct array with every record inline. Many DOP texts refer to this as **AoS** logically; when discussing the Java heap, calling it **Array of Objects** helps avoid false physical assumptions.

### 11.2. Structure of Arrays (SoA) with Primitive Arrays

```java
final class ParticleColumns {
    final int size;
    final int[] id;
    final float[] x;
    final float[] y;
    final float[] vx;
    final float[] vy;
    final boolean[] active;

    ParticleColumns(int size) {
        if (size < 0) {
            throw new IllegalArgumentException("size");
        }

        this.size = size;
        this.id = new int[size];
        this.x = new float[size];
        this.y = new float[size];
        this.vx = new float[size];
        this.vy = new float[size];
        this.active = new boolean[size];
    }

    void assertValid() {
        if (
            id.length != size ||
            x.length != size ||
            y.length != size ||
            vx.length != size ||
            vy.length != size ||
            active.length != size
        ) {
            throw new IllegalStateException(
                "Column lengths do not match"
            );
        }
    }
}

static void stepColumns(
    ParticleColumns p,
    float dt
) {
    p.assertValid();

    for (int i = 0; i < p.size; i++) {
        if (!p.active[i]) continue;

        p.x[i] += p.vx[i] * dt;
        p.y[i] += p.vy[i] * dt;
    }
}
```

This is **one authoritative representation composed of multiple row-aligned columns**, not six independent copies of the same object. At every index `i`, `id[i]`, `x[i]`, `vx[i]`, and `active[i]` must belong to **the same logical particle**.

### 11.3. Estimating SoA Payload

With \(N=1{,}000{,}000\):

| Column | Assumed Bytes/Value in Model | Payload |
| --- | ---: | ---: |
| `id[]` | 4 | 4 MB |
| `x[]` | 4 | 4 MB |
| `y[]` | 4 | 4 MB |
| `vx[]` | 4 | 4 MB |
| `vy[]` | 4 | 4 MB |
| `active[]` | Assumed 1 byte/slot on target runtime | 1 MB |
| **Total payload** |  | **21 MB** |

Add **six array headers**, the `ParticleColumns` object and its reference fields, padding/alignment, and other runtime regions.

Compared to the assumed 44 MB AoO figure, the rough difference is ~23 MB of payload/overhead across one million elements, yet **this does not imply double the speed**. SoA also carries column-management costs and can perform worse if workloads mostly read all fields of individual records across small sets.

### 11.4. Benefits Appear Only When Used Appropriately

A kernel updating positions reads `x, y, vx, vy`; SoA scans those columns via linear indexing. A system filtering only by `x` avoids touching `id, active, y, vx, vy` unless the algorithm needs them.

When the same kernel runs repeatedly, SoA can favor prefetching and vectorization. Still, there is no guarantee the JVM auto-vectorizes every loop; aliasing, layout, JIT, and CPU also matter.

## 12. Verifying Both Representations Produce Identical Data

Benchmarking two versions before checking result equivalence is a methodological error.

```java
import java.util.Arrays;

public class LayoutEquivalence {
    static Particle[] newObjects(int n) {
        Particle[] a = new Particle[n];

        for (int i = 0; i < n; i++) {
            a[i] = new Particle(
                i,
                i * 0.5f,
                i * 0.25f,
                (i % 11) - 5,
                (i % 7) - 3,
                i % 4 != 0
            );
        }
        return a;
    }

    static ParticleColumns newColumns(int n) {
        ParticleColumns p = new ParticleColumns(n);

        for (int i = 0; i < n; i++) {
            p.id[i] = i;
            p.x[i] = i * 0.5f;
            p.y[i] = i * 0.25f;
            p.vx[i] = (i % 11) - 5;
            p.vy[i] = (i % 7) - 3;
            p.active[i] = i % 4 != 0;
        }
        return p;
    }

    static void check(
        Particle[] objects,
        ParticleColumns columns
    ) {
        if (objects.length != columns.size) {
            throw new AssertionError("Sizes differ");
        }

        for (int i = 0; i < objects.length; i++) {
            Particle o = objects[i];

            if (
                o.id != columns.id[i] ||
                o.active != columns.active[i] ||
                Float.floatToIntBits(o.x) !=
                    Float.floatToIntBits(columns.x[i]) ||
                Float.floatToIntBits(o.y) !=
                    Float.floatToIntBits(columns.y[i])
            ) {
                throw new AssertionError(
                    "Mismatch at particle " + i
                );
            }
        }
    }

    public static void main(String[] args) {
        int n = 10_003;
        Particle[] objects = newObjects(n);
        ParticleColumns columns = newColumns(n);

        for (int frame = 0; frame < 20; frame++) {
            stepObjects(objects, 0.125f);
            stepColumns(columns, 0.125f);
            check(objects, columns);
        }

        System.out.println("PASS");
    }
}
```

**Code organization note:** `Particle`, `ParticleColumns`, `stepObjects`, and `stepColumns` from Section 11 are reused definitions. To run as a complete program, place the corresponding static methods inside `LayoutEquivalence` and declare the two data classes in the same package. The test snippet alone is not self-contained if copied in isolation.

The comparison uses `Float.floatToIntBits` to check bit representations of float results, noting it canonicalizes `NaN` values per API rules. For other arithmetic kernels or JIT/runtime optimizations, contracts might allow bounded tolerance rather than bit-for-bit equality. Here the test verifies **identical logical data, operation order, and ID mapping**.

### 12.1. When SoA Compacts/Swaps, Index Is Not Identity

If an entity is removed via swap-and-pop, `id[last]` and **all other columns** must move into the vacated row; the `id → index` map must update for the swapped entity. Otherwise, after a few inserts/deletes, the program can update the wrong entity's position even while all arrays keep matching lengths.

In ECS, you can store generational entity handles and apply structural changes at barriers. Never expose an SoA `row` index to APIs as a durable identifier.

## 13. `record`, Immutability, and `final` Do Not Mean Inline Layout

A Java `record` serves as a clear **data carrier**:

```java
record Point(float x, float y) {}

Point p = new Point(1.5f, 2.5f);
```

However, a `Point[]` contains **references to record instances** under the standard class/record model, rather than converting into two float columns or an inline value array.

Common misconceptions:

- **`record` does not eliminate object headers** when the runtime materializes regular instances.
- **`final` does not guarantee stack allocation**, nor turn an object into a C struct.
- **Immutability does not guarantee contiguous layout**. An immutable graph of millions of objects still carries headers and references.
- **Records are not deeply immutable** if they hold references to mutable objects like `List` or arrays.

### 13.1. Escape Analysis Can Optimize Temporary Objects

A JVM/JIT may determine an object does not **escape** the optimization scope, and eliminate certain allocations via **scalar replacement** or related techniques:

```java
static int squaredLength(int x, int y) {
    PointInt p = new PointInt(x, y);
    return p.x * p.x + p.y * p.y;
}

static final class PointInt {
    final int x;
    final int y;

    PointInt(int x, int y) {
        this.x = x;
        this.y = y;
    }
}
```

In a well-optimized JIT context, `new PointInt(...)` may **create no real heap object**. Still, that depends on JIT, escape, inlining, profiling, and execution paths. Never claim "a final class is always scalar-replaced" or "`new` always costs a heap object."

### 13.2. Value/Inline Types Are a Separate Runtime Topic

Ongoing JVM developments for **value classes / inline representation** may change trade-offs between identity objects and inline data in certain contexts. However, do not assume they are available, enabled, or share identical semantics across all JDKs.

When making current architectural choices, rely on types and features **genuinely supported by your deployment runtime**. With standard Java classes and records, measure the layout your current runtime uses rather than extrapolating from future roadmaps.

## 14. Boxing: Going from `long` to `Long` Alters the Allocation Graph

Consider:

```java
long[] primitive = new long[1_000_000];

Long[] boxed = new Long[1_000_000];

for (int i = 0; i < boxed.length; i++) {
    boxed[i] = Long.valueOf(
        1_000_000_000L + i
    );
}
```

`long[]` holds one million 64-bit primitive values inside one array object. `Long[]` holds **one million reference slots** pointing to `Long` wrappers (in this specific example, distinct values outside common wrapper cache ranges).

Assumed **64-bit HotSpot model, classic 12-byte header, 8-byte alignment, 4-byte compressed reference**:

- Each `Long` wrapper has an 8-byte `long value`; \(12+8=20\), aligned to 8 bytes gives **24 bytes**.
- Each `Long[]` reference slot takes roughly **4 bytes**.
- Rough total \(24+4=28\) bytes/value, excluding array header, metadata, and optimizations.
- `long[]` needs roughly **8 bytes/value**, plus one array header.

That is roughly a **3.5x** assumed payload+instance footprint ratio for this example, not a guarantee across every JVM.

### 14.1. Never Assume Every Boxing Allocates a Fresh Wrapper

`Long.valueOf` and other wrappers may cache certain values. The JIT can also eliminate temporary non-escaping allocations. In some setups, existing wrappers may be shared across multiple references.

To measure overhead, specify **data creation patterns, value ranges, and lifetimes**. A test with one million slots all pointing to one cached wrapper is not equivalent to one million distinct wrappers.

### 14.2. General Collections Use Wrappers for Primitives

`ArrayList<Long>` stores `Long` wrapper objects, not inline primitive `long`s inside its backing array slots. For large datasets, `long[]` or specialized primitive collections (if appropriate and allowed in the project) may be worth considering.

Still, `List<Long>` offers library semantics, `null`, iterators, generic APIs, and expressiveness. **Do not discard those contracts solely over a byte calculation.**

## 15. `ArrayList<Particle>` and Capacity

An `ArrayList<Particle>` typically involves:

- The `ArrayList` wrapper object with management fields.
- A backing array holding references to `Particle`.
- The actual `Particle` objects inserted.
- Potential **capacity larger than size** due to growth steps.

```java
ArrayList<Particle> particles = new ArrayList<>();
```

As elements are added, the backing array may reallocate and copy references depending on library implementation and scale.

### 15.1. Capacity and Size Differ

Suppose a list holds \(N=1\,000\,000\) entities while backing-array capacity is larger. Every spare capacity slot can still occupy a reference slot in the array even though `size()` excludes it.

Do not estimate `ArrayList` footprint as `N * shallowSize(Particle)` while forgetting the wrapper and backing references; equally, do not assert capacity always grows by one exact fixed ratio across all JDKs.

### 15.2. Lists Containing Nulls and Aliases

Two slots in a `List` can reference **the exact same instance**. Lists can also hold `null` when APIs allow. Therefore, the `GraphLayout` of an entire list cannot be calculated simply as "element count × single object size" when aliases, caching, shared subgraphs, or nulls exist.

## 16. `String` and Compact Strings: Representations Vary by Runtime

`String` is immutable under Java's contract, yet **its internal representation is not standardized by the Java API**.

Many modern HotSpot JDKs optimize with **compact strings**, storing contents in a `byte[]` plus an internal encoding coder rather than always allocating a `char[]` per code unit. Strings within compatible character ranges use a more compact representation; others require UTF-16 storage.

### 16.1. Never Use `length() * 2` as a `String`'s Heap Size

`String.length()` returns the count of **UTF-16 code units**, not user-perceived Unicode characters, and does not directly equal content heap bytes.

A `String`'s footprint may include:

- Shallow size of the `String` object.
- Reference and implementation metadata fields.
- Backing array and its array header.
- Internal capacity/encoding overhead if any.
- Sharing or deduplication of backing data across strings.
- Interning or allocation optimizations.

**Never inspect private `String` fields via reflection in production features**; internal layout can change and is guarded by Java Platform Module System encapsulation.

### 16.2. String Deduplication and Interning

Some GCs/runtimes support **String deduplication** or similar backing-data sharing mechanisms. `String.intern()` provides canonical pool semantics with distinct trade-offs in lifecycle, memory, and lookup overhead.

When measuring heap across millions of records with repeated labels, repetition rates, GC timing, and dedup policies can cause large variations. Never claim "every `String` in a `List` always owns a separate byte array" or "identical `String`s automatically share buffers."

## 17. Complex Object Graphs: Maps, Nodes, Wrappers, and Nested Arrays

A small JSON payload mapped into a Java object graph can span many levels:

```text
Order
 ├── id: String
 ├── customer: Customer
 │    └── name: String
 └── items: ArrayList<Item>
      ├── Item
      │    ├── sku: String
      │    └── price: Money
      └── Item
           ├── sku: String
           └── price: Money
```

Each node can be an object with headers and padding; reference fields link the graph. If identical SKUs or Currencies are shared, actual graph footprint may be smaller than a naive per-record sum.

### 17.1. `HashMap` Has Overhead Beyond Keys and Values

`HashMap<K,V>` may include bucket tables, entry/node objects, key/value objects, hash metadata, and spare capacity. Exact object/byte counts depend on implementation, load factor, table size, collisions, keys/values, and runtime optimizations.

Never use a fixed formula like "a HashMap entry is always X bytes" across all JDKs and workloads.

### 17.2. DOP Design: Hot and Cold Data

A pipeline processing millions of records can separate:

- **Hot columns:** `priceMinor[], quantity[], statusCode[]` scanned for computations.
- **Cold metadata:** customer names, notes, SKU text, and descriptive graphs used only when rendering details.
- **Stable ID mapping:** business ID or handle linking the two sides.

Converting from an object graph into hot columns can happen **once at the compute boundary**, returning contracted DTOs afterward. Avoid keeping both a mutable object graph and a mutable SoA without clear source-of-truth rules.

## 18. GC, Allocation Rate, and Memory Locality

Object size is only part of the picture. Compare two systems:

- 200 MB of live data, allocating 2 GB of temporary objects per second.
- 2 GB of steady live data, allocating almost nothing new.

These two workloads can exhibit **vastly different GC behavior and latencies** despite similar point-in-time heap used.

### 18.1. Allocation Rate

`Allocation rate` is the bytes allocated over a time window, not total live memory.

Example:

```java
for (int i = 0; i < n; i++) {
    Particle p = new Particle(i, 0f, 0f, 1f, 1f, true);
    consume(p);
}
```

If objects escape, the loop drives heavy allocation and GC pressure. If the JIT inlines `consume` and proves `p` does not escape, part of the allocation may be eliminated. **Profile on the real runtime and execution path** rather than guessing from `new`.

### 18.2. TLABs and Fast Allocation

Many HotSpot setups use **Thread-Local Allocation Buffers (TLABs)** for standard allocation. Creating small objects can be fast on hot paths, so saying "every `new` is a `malloc` syscall" is wrong.

Even when allocation is fast, **many live objects** still increase footprint, graph traversal, and cache pressure. Representation optimization must measure both allocation/GC and scan time.

### 18.3. Moving/Compacting GC and Layout

Collectors can relocate objects to reclaim or compact heap space. Physical addresses are not part of Java's API. Instance locations shift over time; two objects initially adjacent have no long-term adjacency guarantee.

Array storage for primitives lets elements be indexed sequentially within one array, yet **offers no guarantee of fixed CPU cache-line alignment**, constant heap addresses, or that huge chunks all reside on the same NUMA node.

### 18.4. Very Large Objects and Collectors

Some collectors handle humongous objects or arrays specially, making allocation and fragmentation behave differently from many small objects. Exact rules and thresholds vary by collector, version, and settings; do not assume one giant array always beats chunking.

Chunking into multiple primitive arrays can help manage working sets and parallelism, while adding array headers and mapping logic. Measure empirically.

## 19. Java Heap, Direct Buffers, and Off-Heap Memory

A frequent question is: "If heap objects cost headers, isn't moving everything to direct memory better?"

The answer is not simple.

### 19.1. Primitive Arrays on the Java Heap

```java
float[] values = new float[1_000_000];
```

`values` is an array object managed by the JVM/GC. It has a header and primitive elements. The element region suits indexed access, though object addresses are not a stable API for normal Java code.

### 19.2. `DirectByteBuffer`

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer buffer = ByteBuffer
    .allocateDirect(4 * 1_000_000)
    .order(ByteOrder.nativeOrder());

for (int i = 0; i < 1_000_000; i++) {
    buffer.putFloat(i * 4, i * 0.5f);
}

float first = buffer.getFloat(0);
```

A direct buffer typically uses native memory or an equivalent off-heap mechanism, yet still carries **a Java wrapper object representing the buffer**, metadata/lifecycle state, and native memory management overhead.

**Questions to verify:**

- Which runtime mechanism manages address, alignment, and lifetime?
- Is there a separate direct-memory limit?
- What bounds checks or access overheads apply to reads/writes?
- Has byte order been explicitly defined?
- Could a worker or native library still hold a view when the buffer is closed/freed?
- Is copying required across JNI/network boundaries?
- Do Java heap tools even see the native payload?

Never state unconditionally that "direct buffers have zero overhead" or "GC has nothing to do with direct-buffer lifetimes." Wrapper lifecycles and cleanup mechanisms can still interact with GC or resource scopes.

### 19.3. `ByteBuffer` Does Not Provide Type-Safe Field Layout Automatically

If storing `Particle` records inside a `ByteBuffer`, you must define **stride, offsets, byte order, and alignment**:

```text
24 bytes per record, illustrative custom layout:

offset  0: id       int32
offset  4: x        float32
offset  8: y        float32
offset 12: vx       float32
offset 16: vy       float32
offset 20: flags    int32

stride = 24 bytes
```

This is an **application-defined binary contract**. Unlike regular Java object layouts, you control offsets, yet must manually guard against overflow, bounds, schema versions, and ownership.

### 19.4. Newer Memory APIs

Some JDKs provide memory-segment/arena APIs with clearer lifecycle rules than manual native pointer handling. Exact availability and APIs depend on the project's target Java version. Never adopt them in portable code without verifying the target version.

The right question is not **whether heap or off-heap is always faster**, but **which boundary needs explicit binary layout and whose lifetime is proven safe**.

## 20. Measuring Object Layout with JOL

**JOL (Java Object Layout)** is a library/tool commonly used to inspect JVM object layouts—headers, field offsets, alignment, and graph footprints.

JOL **is not built into the Java SE API**. Running the example requires adding a JOL dependency compatible with your JDK and environment. Module access and instrumentation permissions also vary across releases and runtime configurations.

### 20.1. A Layout Probe Program

```java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;
import org.openjdk.jol.vm.VM;

public class LayoutProbe {
    static final class Tiny {
        byte flag;
    }

    static final class Coordinates {
        int x;
        long timestamp;
        boolean valid;
    }

    public static void main(String[] args) {
        System.out.println(VM.current().details());

        System.out.println(
            ClassLayout.parseClass(Tiny.class).toPrintable()
        );

        System.out.println(
            ClassLayout.parseClass(Coordinates.class).toPrintable()
        );

        Coordinates c = new Coordinates();
        c.x = 10;
        c.timestamp = 123456789L;
        c.valid = true;

        System.out.println(
            ClassLayout.parseInstance(c).toPrintable()
        );

        Object[] graph = new Object[3];
        graph[0] = c;
        graph[1] = new Tiny();
        graph[2] = c; // Same instance referenced twice.

        System.out.println(
            GraphLayout.parseInstance((Object) graph).toFootprint()
        );
    }
}
```

Interpret outputs according to their exact scope:

- `ClassLayout`: a model/observation of field offsets, headers, and instance size under the current runtime and JOL mechanism.
- `GraphLayout`: footprint of the object graph reachable from the supplied root, not the **retained size of objects across the whole application**.
- `VM.current().details()`: VM description and relevant layout assumptions.

Casting `(Object) graph` intentionally prevents passing the array as varargs elements, treating the whole array as **a single root**.

### 20.2. Measuring Three Classes with Comparable Logical Payloads

Compare:

```java
final class OneFlag {
    boolean flag;
}

final class OneLong {
    long value;
}

final class ThreeFields {
    boolean flag;
    long timestamp;
    int count;
}
```

Questions to answer from JOL:

1. How many header bytes does this runtime use?
2. At what offset is `boolean`, and is there padding?
3. At what offset is `long` placed?
4. Does field declaration order match offset order?
5. What is the trailing object alignment?
6. Do outputs change when changing flags, JDKs, or architecture?

Never take `ThreeFields`'s layout on one machine and rely on its offsets in business code as an **immutable API**.

### 20.3. JOL Does Not Replace Runtime Profiling

A class layout of "40 bytes/instance" does not tell you:

- Is that object even materialized in the hot kernel?
- How many instances per second are allocated?
- How many instances survive GC?
- Do objects sit near each other in the actual heap?
- How many cache misses do hot fields cause?
- What are GC pauses, CPU time, and end-to-end latency?

JOL answers **structural questions**, not the entire performance problem.

## 21. `Instrumentation.getObjectSize` and Shallow Measurement Limits

Java provides an API for Java agents:

```java
import java.lang.instrument.Instrumentation;

public final class SizeAgent {
    private static volatile Instrumentation instrumentation;

    public static void premain(
        String args,
        Instrumentation inst
    ) {
        instrumentation = inst;
    }

    public static long shallowSize(Object object) {
        if (instrumentation == null) {
            throw new IllegalStateException(
                "Java agent has not been started"
            );
        }
        return instrumentation.getObjectSize(object);
    }
}
```

To use it properly, the application must launch with a packaged agent jar and proper manifest headers. The snippet above **is not a standalone runnable program** without the agent jar and runtime configuration.

**Key point:** `Instrumentation.getObjectSize` reports an **implementation-dependent estimate** of storage for **a single object**, **excluding referenced objects**. Results are not a portable `sizeof`, and do not reflect retained heap or total GC cost.

### 21.1. Cross-Checking JOL and Instrumentation

A thorough investigation workflow:

1. Run on the **exact JDK build** used by the application.
2. Record all relevant JVM flags.
3. Inspect layout and instance size with JOL.
4. Cross-check shallow size with an agent if available.
5. Use heap dumps/profilers to check graph and retained sizes.
6. Use allocation/JFR profilers to check runtime reality.

If tools disagree, **do not arbitrarily pick the smaller number**. Analyze measurement scope, layout estimation rules, internal access permissions, and JIT-optimized paths.

## 22. Verify JVM Configuration Before Citing Numbers

Because the exact same code runs across developer laptops, CI, and production, object layouts can differ. Every size report or benchmark should include an **environment configuration record**.

### 22.1. Minimum Information to Record

| Category | Information to Record |
| --- | --- |
| JDK | Vendor/distribution, version, build |
| JVM | HotSpot vs. other implementation, 32/64-bit |
| Heap | `-Xms`, `-Xmx`, container/process limits |
| References | Effective status of compressed oops and class pointers if supported |
| Header | Header mode, including compact if applicable |
| Alignment | `ObjectAlignmentInBytes` or equivalent |
| GC | Selected collector and significant modes |
| JIT | Tiered compilation or execution modes affecting benchmarks |
| Workload | `N`, data types, active ratio, reuse count |
| Tooling | Versions of JOL/JFR/profilers and measurement methodology |

### 22.2. Common Diagnostic Commands on HotSpot

```text
java -version

java -XshowSettings:vm -version

java -XX:+PrintFlagsFinal -version

jcmd <pid> VM.flags

jcmd <pid> VM.info

jcmd <pid> GC.heap_info
```

**Note:** availability, output, flag names, attach permissions, and execution rights vary by JDK/JVM, OS, container, and security policy. These commands are **diagnostic examples** for authorized learning environments, not instructions to modify production JVM flags blindly.

Related HotSpot flags often have names like:

```text
UseCompressedOops
UseCompressedClassPointers
ObjectAlignmentInBytes
```

Verify their existence and effective values **on the actual target runtime**. Other header flags or features appear only in specific releases; never let application source depend on a specific flag name.

### 22.3. Never Confuse Command Expectations with Actual Results

Never guess outputs without running tools—such as "every HotSpot build enables compressed oops" or "a large `-Xmx` definitely disables compression." Ergonomics and limits depend on multiple conditions. Base performance conclusions on **observed effective VM flags**.

## 23. Stress-Testing Assumptions: A Header Change Does Not Always Save Equal Bytes

Consider a tiny class:

```java
final class Tiny {
    byte value;
}
```

Assume 1-byte field payload and 8-byte alignment.

| Assumed Header | Before Rounding | Assumed Instance Size |
| --- | ---: | ---: |
| 8 bytes | \(8+1=9\) | 16 bytes |
| 12 bytes | \(12+1=13\) | 16 bytes |
| 16 bytes | \(16+1=17\) | 24 bytes |

Important conclusions:

- Shrinking header from 12 to 8 bytes **does not necessarily** shrink `Tiny`, because both round up to 16.
- Growing header from 12 to 16 bytes can push an object past an alignment boundary, jumping from 16 to 24.
- For another class, actual byte savings can differ.

Hence, never extrapolate **"header shrinks by 4 bytes → every instance saves 4 bytes."** Account for alignment and field layout.

### 23.1. Changing Alignment Can Also Increase Padding

Suppose header + fields total 33 bytes:

| Alignment | Rounded Result |
| --- | ---: |
| 8 | 40 bytes |
| 16 | 48 bytes |
| 32 | 64 bytes |

This is pure arithmetic for illustration; not all alignment values are supported or beneficial on every JVM.

### 23.2. Reference Width Changes Can Impact Graphs More Than Single Objects

If `Object[]` holds one million slots:

- 4-byte references: ~4 MB payload.
- 8-byte references: ~8 MB payload.

A ~4 MB difference comes from array slots alone, **excluding** the objects those slots reference. If instances also hold many reference fields, impact compounds. Conversely, classes holding only primitives are less sensitive to ordinary reference width, even if headers change.

## 24. Bitsets and Packing Flags: Saving Bytes with Trade-Offs

One million `boolean` values in some HotSpot setups may take roughly one million bytes of payload in a `boolean[]`. If each flag needs only one bit and fits bitmap access, ideal payload size is:

\[
\left\lceil \frac{N}{8} \right\rceil\text{ bytes}.
\]

For \(N=1{,}000{,}000\), roughly 125,000 bytes instead of 1,000,000 bytes, **assuming** the runtime uses one byte per boolean and excluding headers/capacity.

### 24.1. A Simple Bitmap Using `long[]`

```java
final class ActiveBits {
    private final long[] words;
    private final int size;

    ActiveBits(int size) {
        if (size < 0) {
            throw new IllegalArgumentException("size");
        }
        this.size = size;
        this.words = new long[
            (int) ((size + 63L) / 64L)
        ];
    }

    void set(int index, boolean active) {
        check(index);
        int word = index >>> 6;
        long mask = 1L << (index & 63);

        if (active) words[word] |= mask;
        else words[word] &= ~mask;
    }

    boolean get(int index) {
        check(index);
        int word = index >>> 6;
        return (words[word] & (1L << (index & 63))) != 0;
    }

    private void check(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException();
        }
    }
}
```

This code highlights **index → word + bit** math; in production, `java.util.BitSet` or a dedicated structure may be used. For huge sizes, compute word counts in wide types and handle array-size limits explicitly.

### 24.2. Why Bitsets Are Not Always Faster

- Accessing a flag requires computing word index and bit mask.
- Two workers updating different bits inside the same word create **read-modify-write contention**, even when logically touching distinct entities.
- Atomic updates on shared words require dedicated synchronization mechanisms.
- A kernel scanning/writing flags sequentially may run faster on `boolean[]` or `byte[]` thanks to simpler code, JIT-dependent.
- Conversely, counting or scanning active bits can leverage word-level operations like popcount.

**This matters especially for concurrency:** packing two entities' flags into the same word breaks the assumption "each worker writes an independent slot." Ownership must be analyzed at the **actual access unit**, not just entity ID.

### 24.3. Note on the Bitmap Allocator Expression

The allocation formula in the example illustrates **Java array bounds**, not a universal allocator for arbitrary sizes. A clearer, easily verified version for bounded workloads:

```java
static long[] newWordsFor(int size) {
    if (size < 0) {
        throw new IllegalArgumentException("size");
    }
    int wordCount = (int) ((size + 63L) / 64L);
    return new long[wordCount];
}
```

Because `size` is a non-negative `int`, adding `63L` in `long` before dividing avoids `int` overflow. Actual allocation can still fail due to heap limits or JVM array limits. **Use this transparent calculation** when implementing a minimal bitmap.

## 25. Cache Locality, False Sharing, and `@Contended`

Object layout affects two distinct issues:

- **Spatial locality:** do frequently accessed fields sit close together so a cache line brings in useful values?
- **False sharing:** do two threads write logically distinct variables that happen to share the same cache line, causing coherence traffic?

### 25.1. Per-Worker Counters Example

```java
final class Counters {
    volatile long count0;
    volatile long count1;
}
```

If two workers continuously update these separate fields, they can trigger false sharing **under certain layouts and cache configurations**, despite writing distinct fields. Yet you cannot prove two fields share a cache line from source code alone.

### 25.2. `@Contended` Is an Implementation-Specific Solution

Some HotSpot setups support padding mechanisms tied to `@Contended` and related options. This **is not a portable Java SE API annotation for arbitrary application use**. Access rights, internal packages, restrictive flags, and padding widths vary across runtimes.

Usually easier-to-manage alternatives:

- Give each worker a local counter and merge after joining.
- Use `LongAdder` when high counter throughput is needed and eventual sum-reading semantics fit.
- Partition by chunks/buffers with explicit ownership.
- Use manual padding only when a profiler points directly to a hot cache-line conflict.

**Never pad every object everywhere**, as that inflates heap footprint and hurts locality.

### 25.3. Cache Lines Are Not Object Alignment

For example, a CPU may use 64-byte cache lines while the JVM uses 8-byte object alignment. **These two units are completely distinct**. An object can be smaller or larger than a cache line, multiple objects can share a line, and references do not reveal exact physical alignment relative to cache lines.

## 26. Object Layout and the Java Memory Model: Do Not Confuse Byte Offsets with Concurrency Rights

Knowing `x`'s byte offset inside an object does not tell you whether multiple threads may read/write `x` safely.

`final` provides initialization safety rules under the Java Memory Model when objects are properly constructed and published. `volatile` provides visibility and ordering semantics for relevant fields. `synchronized`, locks, and atomics provide synchronization. **None of these can be replaced by "spacing two fields 64 bytes apart."**

### 26.1. Immutable Snapshot Example

```java
record FrameConfig(float dt, float damping) {}

FrameConfig cfg = new FrameConfig(0.016f, 0.98f);
```

Multiple workers can safely read this stable configuration provided **the object reference is safely published** and no nested mutable state breaks the contract.

Whether the JIT optimizes a record's layout or allocation does not waive the requirement for **safe publication** of shared cross-thread state.

### 26.2. SoA and Exclusive Write Ownership by Chunk

```text
ParticleColumns:
  x[], y[], vx[], vy[]

Worker 0:
  writes x[0..999], y[0..999]

Worker 1:
  writes x[1000..1999], y[1000..1999]

Both only read stable vx[], vy[].
```

If ranges are disjoint, buffers remain live, nobody concurrently compacts/reallocates, and a join barrier precedes publication, **no per-element mutex is needed for position updates**. That benefit comes from data ownership partitioning, not from JVM object header size.

If two workers update two bits inside the same `long` bitmap word using non-atomic operations, entity-ID partitioning **is not enough**; the true unit of mutation is the shared word.

## 27. Benchmarking Java Properly: JMH, Warm-Up, and Allocations

A very common mistake:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    PointInt p = new PointInt(i, i + 1);
}
long elapsed = System.nanoTime() - start;
```

This **is not a reliable object allocation measurement**. The JIT can eliminate the objects and loop entirely because nothing observes a result. Even with non-zero times, JVM warm-up, tiered compilation, GC, frequency scaling, and noise skew results.

### 27.1. Using JMH for Microbenchmarks

**JMH (Java Microbenchmark Harness)** manages warm-up, forks, repeated trials, and JVM benchmark structure. It requires appropriate project dependencies/plugins and is not built into Java SE.

Example using `Particle` and `ParticleColumns` from Section 11:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class LayoutReadBenchmark {
    @Param({"1000", "100000"})
    public int n;

    private Particle[] objects;
    private ParticleColumns columns;

    @Setup(Level.Trial)
    public void setup() {
        objects = new Particle[n];
        columns = new ParticleColumns(n);

        for (int i = 0; i < n; i++) {
            objects[i] = new Particle(
                i, i * 0.5f, i * 0.25f,
                1f, 2f, true
            );

            columns.id[i] = i;
            columns.x[i] = i * 0.5f;
            columns.y[i] = i * 0.25f;
            columns.vx[i] = 1f;
            columns.vy[i] = 2f;
            columns.active[i] = true;
        }
    }

    @Benchmark
    public float sumObjectX() {
        float total = 0f;
        for (Particle p : objects) {
            total += p.x;
        }
        return total;
    }

    @Benchmark
    public float sumColumnX() {
        float total = 0f;
        for (int i = 0; i < columns.size; i++) {
            total += columns.x[i];
        }
        return total;
    }
}
```

JMH consumes returned values, reducing naive dead-code elimination risks. Still, consider JIT inlining, escape analysis, cache effects, access patterns, and total real workload.

### 27.2. Why This Single Measurement Does Not Decide the Whole System

Benchmarking **only a single `x` column** naturally favors SoA. Real applications may also:

- Parse DTOs, validate data, and check permissions.
- Convert object graphs to SoA.
- Run multiple kernels, some needing entire records.
- Insert/delete entities and maintain ID mappings.
- Serialize outputs back into DTOs.
- Persist to databases and perform I/O.
- Handle concurrent requests.

Measure **end-to-end** or representative multi-phase benchmarks. If conversion costs 30 ms while the kernel saves 1 ms for a single pass, the design gets worse unless layout reuse amortizes conversion.

### 27.3. Controls to Maintain

- Same JVM vendor/build and flags.
- Same input data and identical results.
- Same `N`, active ratio, and ID distribution.
- Proper warm-up, multiple forks/iterations.
- Explicitly state whether allocation/initialization cost is included.
- Never silently switch numeric types (`float` to `double`) without accounting for differences.
- Never compare AoO vs. SoA when one performs extra work.
- Check allocation rate, GC pauses, and peak heap for allocation-heavy workloads.

## 28. JFR, Heap Dumps, and Empirical Observation

Beyond JOL and JMH, understanding **live objects and runtime allocations** calls for diagnostic tooling.

### 28.1. Java Flight Recorder (JFR)

JFR captures allocation, GC, CPU, and runtime events depending on enabled settings.

Example command on supporting JVMs:

```text
java -XX:StartFlightRecording=filename=layout.jfr,duration=30s -jar app.jar
```

This is an example command for authorized test environments, **not a measurement executed here**. Event sampling and allocation recording have accuracy limits and overhead; understand recording configuration.

### 28.2. Heap Dumps and Dominator Trees

Heap dumps inspect **live/reachable** objects at a point in time. Analysis tools provide:

- Instance counts per class.
- Shallow heap and estimated retained heap.
- GC root chains keeping objects alive.
- Unusually large wrapper, array, or string populations.
- Dominator trees pinpointing what retains a subgraph.

Taking heap dumps can consume RAM, I/O, and stall latency, and captures sensitive data. Never trigger heap dumps carelessly in production without operational and security plans.

### 28.3. Native Memory Tracking and Direct Memory

If an application uses direct buffers, JNI, or runtime code caches, inspecting only the Java heap misses major footprint components. Some HotSpot builds provide **Native Memory Tracking (NMT)** and related tools to categorize native allocations.

Availability and detail depend on flags; NMT carries overhead and does not replace OS-level RSS tools.

### 28.4. Matching Tools to Questions

| Question | Appropriate Tool / Technique |
| --- | --- |
| At what offset is a field on this JVM? | JOL, runtime layout inspection |
| How large is one shallow object? | JOL / Instrumentation |
| How large is the object graph from a root? | Graph footprint, heap analysis |
| What is retaining objects in memory? | Heap dump + dominator tree |
| Which class is allocating most? | JFR / allocation profiler |
| Is GC inflating latency? | JFR / GC logs, profiler |
| Does SoA scan faster? | JMH + correctness tests |
| Is CPU cache the bottleneck? | Hardware counters / perf profilers where available |
| Why does RSS exceed Java heap? | Native memory / OS process tools |
| What are actual compression & alignment settings? | JVM flags + JOL VM details |

Never let a single `Runtime.freeMemory()` check stand in for all these questions.

## 29. Changing Representation: Calculate Break-Even Before Optimizing

A service receives 100,000 DTOs and converts them into SoA for computation.

Let:

- \(C\): time to convert the object graph into primitive arrays.
- \(T_o\): time for one compute pass directly over the object graph.
- \(T_s\): time for one compute pass over prepared SoA.
- \(F\): number of compute passes over the same representation.
- \(P\): projection/serialization cost if results must return as object DTOs.

Simple model:

\[
T_{\mathrm{objects}}=F\cdot T_o
\]

\[
T_{\mathrm{SoA}}=C+F\cdot T_s+P.
\]

SoA saves time in this model when:

\[
C+P < F(T_o-T_s).
\]

### 29.1. Illustrative Arithmetic Example

Suppose on an illustrative workload we observe:

- Conversion \(C=20\) ms.
- Output projection \(P=5\) ms.
- Object kernel \(T_o=8\) ms/pass.
- SoA kernel \(T_s=5\) ms/pass.

With \(F=5\):

\[
T_{\mathrm{objects}}=40\text{ ms}
\]

\[
T_{\mathrm{SoA}}=20+25+5=50\text{ ms}.
\]

SoA is **slower** here. With \(F=20\):

\[
T_{\mathrm{objects}}=160\text{ ms}
\]

\[
T_{\mathrm{SoA}}=20+100+5=125\text{ ms}.
\]

SoA is **faster** under these assumed numbers. These figures are not real benchmarks; the exercise highlights **layout reuse count**.

### 29.2. Footprint Optimization Does Not Always Optimize CPU

SoA might shrink peak memory enough to prevent GC thrashing or OOM without speeding up a short kernel. Conversely, a less compact object layout may still be plenty fast when entity counts are small and I/O dominates.

Define explicit measurement targets:

- Lower peak live heap?
- Lower allocation rate / GC pauses?
- Lower p95/p99 latency?
- Higher entity updates/sec?
- Lower native RSS?
- Lower DTO ↔ kernel conversion cost?

There is no single scalar called "DOP performance."

## 30. Ownership, Identity, and Correctness When Optimizing Layout

Moving from `List<Particle>` to `ParticleColumns` changes far more than saving object headers. It introduces constraints:

### 30.1. Source of Truth

If keeping mutable `Particle`s for UI alongside mutable `ParticleColumns` for simulation, define:

- Which copy holds the latest values?
- Through which commands do UI changes flow?
- When are snapshots/DTOs refreshed?
- May any worker mutate the same entity across both representations?
- If an update fails midway, at which boundary does rollback occur?

An easier-to-reason-about design uses **one source of truth per phase**:

```mermaid
flowchart TD
    A["Request DTO / untrusted input"] --> B["Parse + validate"]
    B --> C["Contracted domain data"]
    C --> D["Convert once to SoA workspace if needed"]
    D --> E["Batch/chunk kernel with clear owner"]
    E --> F["Verify invariants and finish phase"]
    F --> G["Snapshot + output DTO"]
    G --> H["Serialize / public API"]
```

Conversion at the API/validation boundary may be **mandatory** to enforce contracts; never eliminate it merely to save copies.

### 30.2. ID Differs from Array Index

If SoA deletes element 10 via swap-and-pop, the last element moves into index 10. Business keys or entity handles **cannot simply be the current array index** if consumers hold them across mutations.

Maintain an `id → denseIndex` mapping or generational handles, especially in ECS.

### 30.3. One Row Equals One Entity

With columns:

```text
id:     [E1, E2, E3]
x:      [x1, x2, x3]
vx:     [v1, v2, v3]
active: [1,  1,  0]
```

Insertions, deletions, and compactions must update **every column**. Misaligning even one column makes the engine apply `E3`'s velocity to `E2`. Faster execution means nothing if ID mappings are corrupted.

### 30.4. Never Read Partially Mutated Data

An SoA chunk currently being mutated by a worker is not a safe snapshot for GUIs or concurrent requests. Enforce ownership, structural barriers, double buffering, or transactions as appropriate. DOP favors **bounding observable mutable state**, not forbidding controlled local mutation.

## 31. Common Misconceptions

**"Every Java object has an exact 12-byte header."** False. That is an assumption from certain classic HotSpot configurations; JVMs, versions, and compact header modes vary.

**"On a 64-bit JVM, every reference is 8 bytes."** False when compressed oops are enabled. Verify on the actual runtime.

**"Compressed class pointers and compressed oops are the same flag."** No. They govern two distinct kinds of reference encoding with separate conditions.

**"Sum of field sizes equals instance size."** False. Headers, field padding, and object alignment apply.

**"Fields always sit in declaration order."** There is no portable offset guarantee.

**"Using `record` makes objects inline structs."** Not for standard class-based records; records do not automatically strip headers or reference indirection.

**"Every `new` in Java source allocates a heap object."** No. The JIT can scalar-replace non-escaping allocations.

**"A `Particle[]` is a contiguous array of Particle structs."** No. It is an array of references to object instances.

**"An `int[][]` is a contiguous 2D block."** No; it is an array of arrays with individual headers and references.

**"`String.length() * 2` is the heap payload of any String."** False. Compact strings, encoding, backing arrays, and sharing affect footprint.

**"`Long.valueOf` always allocates a new wrapper."** No. Caching and JIT optimizations alter observed allocation behavior.

**"JOL measures retained size of all objects in an application."** No. ClassLayout, shallow size, and graph footprint differ in scope; retained size requires reachability and dominator analysis.

**"`Runtime.totalMemory() - freeMemory()` accurately measures one object's size."** No. GC, TLABs, and unrelated allocations make it unreliable for small objects.

**"Using direct buffers removes all overhead and GC concerns."** No. Wrappers, native memory management, lifetimes, and ownership still apply.

**"SoA is always faster than AoO."** No. It helps when scanning a few hot columns, yet adds conversion costs, ID management, and potential locality loss when accessing whole records.

**"Larger alignment is always faster."** No. Padding, heap footprint, and compressed reference encoding can make it counterproductive.

**"Using a boolean bitset saves memory with zero concurrency impact."** No. Bits of distinct entities can share the same word; updates require word-level atomic/ownership rules.

**"Optimizing object layout eliminates GC tuning."** No. Allocation rates, lifetimes, collector choice, heap sizing, pause goals, and workload all matter.

**"One benchmark proves size/speed across every Java runtime."** No. Always record JDK build, flags, workload, methodology, and hardware environment.

## 32. Checklist When Evaluating Object Layout on the JVM

| Question | What to Record or Verify |
| --- | --- |
| **Scope** | Measuring shallow object, graph footprint, retained heap, or allocation rate? |
| **Runtime** | Vendor, JDK version/build, JVM implementation, and architecture? |
| **Header** | Classic vs. compact header; actual active mode? |
| **References** | Are compressed oops / class pointers enabled? |
| **Alignment** | Object alignment and field padding layout? |
| **Object graph** | How many real instances; any sharing, aliasing, or nulls? |
| **Arrays** | Primitive or reference array; spare capacity? |
| **Strings** | Encoding, dedup/interning, backing storage impact? |
| **Boxing** | Wrapper allocations, caching, or escape analysis? |
| **GC** | Object lifetimes, allocation rate, and pause behavior? |
| **Native memory** | Significant direct buffers, JNI, FFM, metaspace, or code cache? |
| **Chosen layout** | AoO/AoS, SoA, chunked SoA, bitmap, or hybrid? |
| **Correctness** | Are IDs, field mappings, ownership, precision, and ordering preserved? |
| **Workload** | Which fields are read, how many passes, insert/delete frequency? |
| **Tooling** | What are JOL, JFR, JMH, or heap profilers actually measuring? |
| **Conclusion** | Did you compare end-to-end instead of just one hot scan loop? |

Missing even one major assumption (such as compressed references disabled or a different header mode) **can throw diagram-based estimates off substantially**.

## 33. Practice Exercises

### Exercise 1: Headers and Alignment

Assume a 12-byte header, 21 bytes of fields + internal padding, and 8-byte alignment.

**Task:** Calculate instance size using `alignUp`. If alignment changes to 16 bytes with everything else unchanged, what is the new size?

**Hint:** \(12+21=33\). Rounded to 8 gives 40; to 16 gives 48. This is an **assumption-based** exercise, not a claim about every real `Particle`.

### Exercise 2: Object Arrays vs. Primitive Columns

One million entities have a 40-byte shallow instance size and a 4-byte/slot reference array.

**Task:** Estimate baseline footprint of `Entity[]` + instances, ignoring array headers and other objects. Compare with SoA data containing one `int`, four `float`s, and one 1-byte flag per entity.

**Hint:** AoO ~44 MB; SoA ~21 MB payload + array headers. Model difference ~23 MB; verify on a real JVM.

### Exercise 3: Reference Compression

With one million reference slots, compare 4-byte vs. 8-byte slots.

**Task:** Compute each array's payload and difference; explain why this does not reveal the size of referenced objects.

**Hint:** 4 MB vs. 8 MB, 4 MB difference; referent payloads live outside the array.

### Exercise 4: Does a Header Change Save Bytes on Every Object?

A class has one `byte` field and 8-byte alignment. Compare 8-, 12-, and 16-byte headers.

**Task:** Compute modeled sizes and state the condition where shrinking headers fails to reduce shallow size due to padding.

**Hint:** 8+1→16, 12+1→16, 16+1→24.

### Exercise 5: Arrays of Arrays

```java
int[][] grid = new int[1000][1000];
```

**Task:** Draw the object graph of `grid`, count total array objects created by this initialization, and compare against `int[] flat = new int[1_000_000]`.

**Hint:** One outer reference array plus one thousand row `int[]` arrays: 1,001 array objects total. A flat array is a single array object, requiring manual index math.

### Exercise 6: Boxing and Cached Wrappers

Compare `long[]` vs. `Long[]` holding one million distinct values outside common cache ranges.

**Task:** Assuming 24-byte wrappers and 4-byte references, compute rough footprint per value; give at least three reasons this cannot be applied universally across all runtimes.

**Hint:** `Long[]` ~28 bytes/value, `long[]` ~8; caching, JIT allocation elimination, layout/heap flags, and sharing all affect reality.

### Exercise 7: Shallow, Graph, and Retained Size

`Customer1` and `Customer2` both reference one `String sharedName`, each retained by a different root.

**Task:** Why can't per-root graph footprints be naively summed to get unique total memory? Why doesn't dropping `Customer1` guarantee freeing `sharedName`?

**Hint:** `SharedString` is a shared object; retained size depends on `Customer2`'s remaining reference.

### Exercise 8: Reading JOL Output

Run JOL on `Tiny`, `Coordinates`, and an `int[11]` on your project's JDK.

**Task:** Record vendor/build, VM details, header, field offsets, object alignment, and actual size; compare against the assumed formula. If they differ, explain via runtime layout rather than blaming the tool.

**Hint:** Keep JVM flags logged and never present size tables stripped of context.

### Exercise 9: String Footprint

There are one million records; 80% use the exact same status string `"PAID"`, while the rest use long strings.

**Task:** List factors that could make String footprint smaller or larger than `records * (header + length*2)`.

**Hint:** Compact strings, interning/deduplication, shared references, backing arrays, and character sets.

### Exercise 10: Testing SoA

Given three entities `E1, E2, E3` with ID, Position, Velocity, and Active columns. Remove `E2` via swap-and-pop.

**Task:** Rewrite all columns and `idToIndex`, explaining why you cannot swap only `id[]`.

**Hint:** `E3` moves from the end into `E2`'s slot; every field must move with `E3`.

### Exercise 11: Computing SoA Break-Even Point

Assume conversion costs 20 ms and projection/serialization adds 5 ms; each AoO pass takes 8 ms while SoA takes 5 ms.

**Task:** Compute the minimum integer number of passes for SoA total time to beat AoO in this model.

**Hint:** \(25+5F<8F\Rightarrow F>25/3\); at least 9 passes.

### Exercise 12: Choosing Measurement Tools

An application's RSS grows rapidly while Java heap used stays flat; it uses large direct buffers.

**Task:** Can JOL explain the whole issue? Recommend tools for Java heap and native memory, plus operational cautions.

**Hint:** JOL covers object layout only; use JFR/heap profilers for heap, NMT/process tools for native; measure directly on authorized runtimes.

### Exercise 13: False Sharing and Bitsets

Two workers update flags for two distinct entities whose bits fall inside the same `long` word of a bitmap.

**Task:** Explain why entity-level partitioning is insufficient when updates use non-atomic read-modify-write on the word; propose proper partitioning.

**Hint:** Partition write ownership by **word**, use atomic bit updates, or merge updates after a barrier.

### Exercise 14: GC and Allocation Rate

Two services both hold 300 MB of live heap. Service A allocates 5 GB/s of temporary objects; Service B allocates only a few MB/s.

**Task:** Why can their GC pauses and CPU differ despite identical live heap? Name metrics to profile.

**Hint:** Allocation rate, lifetime distribution, collection frequency, pause durations, collector config, and escaped objects.

### Exercise 15: JDK Upgrade and Layout Assumptions

The team upgrades JDK or changes container runtime; a small-object footprint benchmark changes.

**Task:** Propose a verification workflow before rewriting AoO to SoA.

**Hint:** Record JVM build/flags, compressed references, header mode, alignment, JOL sizes, heap graph, and benchmark identical workloads; separate layout effects from GC/JIT changes.

## 34. Key Takeaways

**Object layout is a JVM implementation detail, not a fixed byte-level Java contract.** Understanding one object's footprint requires distinguishing headers, field storage, padding, alignment, and reference indirection. Understanding a dataset's footprint requires accounting for array/list wrappers, object graphs, sharing, capacity, boxing, strings, and allocation lifetimes.

Most important points:

- **Never absolutize one number:** 12-byte headers, 4-byte references, and 8-byte alignment are assumptions valid on certain HotSpot builds, not Java laws.
- **Runtime dictates representation:** 32/64-bit, compressed oops, compressed class pointers, compact headers, alignment, JVM build, and GC all affect footprint.
- **Object arrays differ from primitive arrays:** `Particle[]` stores references to separate instances; `float[]` stores primitive values. SoA can cut object counts and indirection for hot column-scanning kernels.
- **Immutability differs from inline layout:** `record` and `final` enforce data contracts, yet do not turn objects into inline structs; the JIT can eliminate allocations in some contexts, though never unconditionally.
- **Measure the right scope:** shallow size, graph footprint, retained size, allocation rate, committed heap, and RSS are distinct metrics. JOL, JFR, JMH, and heap/native profilers answer different questions.
- **Never trade correctness for a few bytes:** SoA columns must stay ID-aligned, buffer ownership must be clear, structural edits must update mappings, and validation/API boundaries must hold.
- **Optimize end-to-end by workload:** moving an object graph to SoA pays off only when locality, batch/SIMD, and GC gains outweigh conversion, mapping, publication, and maintenance costs.

For **DATA_ORIENTED_PROGRAMMING**, understanding object layout is not about avoiding classes at all costs. It helps separate **understandable domain models** from **storage representations suited to compute phases**: keep data and contracts explicit at boundaries, curb shared mutable state, convert representations only at high-value boundaries, and verify with measurements on **the actual production JVM and configuration**.

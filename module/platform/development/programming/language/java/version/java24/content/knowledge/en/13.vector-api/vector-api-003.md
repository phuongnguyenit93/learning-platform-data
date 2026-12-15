# VectorSpecies, Lane Count, and Choosing the Right Species

## 1. Objectives and Vector API status

After this lesson, you will be able to explain the difference between **species**, **shape**, and **lane count**; choose between `SPECIES_PREFERRED`, `SPECIES_MAX`, or a fixed species; compute vector sizes; write SIMD loops with tail handling; and properly evaluate performance for the CPU/JDK in use.

> **Status as of November 2026:** In JDK 24, the Vector API is **JEP 489 — Vector API (Ninth Incubator)**, residing in the `jdk.incubator.vector` module. JDK 25 continues with JEP 508 (Tenth Incubator), JDK 26 with JEP 529 (Eleventh Incubator), and JDK 27 with **JEP 537 (Twelfth Incubator)**. Thus, the feature **has not yet become a standard Java SE API**. To use it, you must pass `--add-modules jdk.incubator.vector` at **both compile and run time**, not `--enable-preview`. Because an incubator may change or be removed in a future release, check the JDK version and keep a scalar option when long-term compatibility is needed.

JDK 24 has passed the normal update cycle for a non-LTS release; for new projects, use a JDK still supported by its vendor. Knowledge of species and lane counts still applies to current Vector API releases, even though the incubator phase persists.

In the `JAVA_VERSION_JAVA24` module, SIMD supports computation over independent numeric data, distinct from Stream Gatherers, Class-File API, virtual threads, AOT, and post-quantum cryptography. Combining SIMD with those technologies requires specific architecture; the Vector API itself does not provide multi-threaded concurrency or enable AOT.

## 2. SIMD, lane, shape, and element type

SIMD (*Single Instruction, Multiple Data*) applies one operation to multiple elements in a vector. Each element holds a primitive value and is called a **lane**.

```text
Array A:       [1] [2] [3] [4]    [5] [6] [7] [8]
Array B:       [8] [7] [6] [5]    [4] [3] [2] [1]
               |   |   |   |      |   |   |   |
               v   v   v   v      v   v   v   v
Result:        [9] [9] [9] [9]    [9] [9] [9] [9]
               < 4 int lanes >    < 4 int lanes >
```

**`VectorSpecies<E>`** represents a specific combination of:

- **Element type (`ETYPE`):** the primitive type stored in each lane, such as `int` or `double`.
- **Vector shape (`VSHAPE`):** total size of the vector in bits, such as 128/256/512 bits.
- **Vector length (`VLENGTH`):** number of lanes in the vector, determined by the shape and element size.

Formula:

```text
species.length() = species.vectorBitSize() / species.elementSize()

Examples:
256 bits / 32 bits per int    = 8 lanes
256 bits / 64 bits per double = 4 lanes
128 bits /  8 bits per byte   = 16 lanes
```

Table of lane counts by nominal shape:

| Element type | Lane size | 128-bit shape | 256-bit shape | 512-bit shape |
|---|---:|---:|---:|---:|
| `byte` | 8 bits | 16 | 32 | 64 |
| `short` | 16 bits | 8 | 16 | 32 |
| `int` / `float` | 32 bits | 4 | 8 | 16 |
| `long` / `double` | 64 bits | 2 | 4 | 8 |

The corresponding vector types are `ByteVector`, `ShortVector`, `IntVector`, `LongVector`, `FloatVector`, and `DoubleVector`. A generic type parameter like `VectorSpecies<Integer>` describes **primitive `int`** lanes, not that each lane holds a boxed `Integer` object.

**Important:** A shape width in the API **does not prove the CPU has native SIMD of that width**. The Vector API can still run correctly when the JVM uses scalar fallback operations; speedup only happens when hardware, the JIT compiler, and the operations support appropriate optimization.

## 3. Reading metadata from VectorSpecies

Example on JDK 24:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> species = IntVector.SPECIES_256;

System.out.println(species.elementType());     // int
System.out.println(species.elementSize());     // 32
System.out.println(species.vectorShape());     // S_256_BIT
System.out.println(species.vectorBitSize());   // 256
System.out.println(species.vectorByteSize());  // 32
System.out.println(species.length());          // 8
```

This is an **illustrative snippet placed inside a method**; a complete Java program is in section 5. Meaning of the accessors:

| API | Meaning | Unit |
|---|---|---|
| `elementType()` | Primitive type of a lane, e.g. `int.class` | Class |
| `elementSize()` | Width of **one lane** | bits |
| `vectorShape()` | Width/shape of the entire vector | `VectorShape` |
| `vectorBitSize()` | Total vector size | bits |
| `vectorByteSize()` | Total vector size | bytes |
| `length()` | Number of lanes **per** vector | elements |

Invariant that always holds:

```java
assert species.length() * species.elementSize()
        == species.vectorBitSize();
```

Do not confuse `species.length()` with byte count. A vector of 8 `int` lanes occupies 8 × 4 = 32 bytes of data, not 8 bytes.

## 4. Choosing preferred, max, or fixed species

### 4.1. SPECIES_PREFERRED: the default choice

```java
VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;

// Equivalent to querying the platform directly:
VectorSpecies<Integer> preferred = VectorSpecies.ofPreferred(int.class);
```

Preferred species obtains the shape **preferred by the current platform**, usually the best choice for the JIT to leverage SIMD on the running machine. The API aims for compatible shapes across element types, making reinterpretations between different lane types more convenient.

**Do not hardcode the lane count of preferred species.** CI or production machines may return 4, 8, 16, or another count depending on hardware and JVM. Correct code must rely on `species.length()` when determining block size.

When reused frequently, storing the species in a `static final` constant is a common pattern to help the JIT optimize:

```java
static final VectorSpecies<Integer> SPECIES =
        IntVector.SPECIES_PREFERRED;
```

### 4.2. SPECIES_MAX: widest width does not mean highest speed

```java
VectorSpecies<Integer> species = IntVector.SPECIES_MAX;
VectorSpecies<Integer> largest =
        VectorSpecies.ofLargestShape(int.class);
```

`SPECIES_MAX` returns the largest suitable shape for a **specific lane type**, which may differ from preferred if the hardware supports larger shapes for certain element types but not uniformly across all of them. Many platforms return the same shape for `SPECIES_MAX` and `SPECIES_PREFERRED`.

Key point: **max is not faster than preferred by default**. Shuffles, type conversions, memory access, JIT lowering, CPU clock frequency, or tail-handling costs can make wider shapes less effective. Choose max only after real benchmarks.

### 4.3. Fixed species: explicit shape

```java
VectorSpecies<Integer> s128 = IntVector.SPECIES_128; // 4 lanes
VectorSpecies<Integer> s256 = IntVector.SPECIES_256; // 8 lanes
VectorSpecies<Integer> s512 = IntVector.SPECIES_512; // 16 lanes
```

You can also construct a species with:

```java
VectorSpecies<Integer> s256 =
        VectorSpecies.of(int.class, VectorShape.S_256_BIT);
```

This requests a **fixed logical shape**, useful when testing algorithms, comparing shapes, or implementing processing with explicit requirements. However, it **does not force the CPU to have 512-bit SIMD registers**; the runtime may still execute via scalar fallback or other lowering strategies.

| Option | When to consider | Risk |
|---|---|---|
| `SPECIES_PREFERRED` | **Default** for portable code across diverse hardware | Lane count varies by machine |
| `SPECIES_MAX` | Experimenting with optimization for a specific lane type | Largest shape is not guaranteed to be fastest |
| `SPECIES_128/256/512` | Testing fixed sizes, performance measurements, specialized algorithms | Other CPUs may lack matching native SIMD |
| `VectorSpecies.of(...)` | Selecting species by program-chosen element type + shape | Must verify correctness of type, shape, and conversions |

**Practical rule:** start with `SPECIES_PREFERRED`; switch to max/fixed only after establishing a scalar baseline and benchmarking on the target machine.

## 5. Program to inspect species on your own machine

Create the file `SpeciesInspector.java`:

```java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class SpeciesInspector {

    static void show(String label, VectorSpecies<?> species) {
        System.out.printf(
                "%-20s type=%-8s shape=%-12s bits=%3d laneBits=%2d lanes=%2d%n",
                label,
                species.elementType().getSimpleName(),
                species.vectorShape(),
                species.vectorBitSize(),
                species.elementSize(),
                species.length());
    }

    public static void main(String[] args) {
        show("int preferred", IntVector.SPECIES_PREFERRED);
        show("int max", IntVector.SPECIES_MAX);
        show("int 128", IntVector.SPECIES_128);
        show("int 256", IntVector.SPECIES_256);
        show("int 512", IntVector.SPECIES_512);
        show("float preferred", FloatVector.SPECIES_PREFERRED);
        show("double preferred", DoubleVector.SPECIES_PREFERRED);
    }
}
```

Verify both `java` and `javac` are **JDK 24**, then run:

```bash
java --version
javac --version
javac --add-modules jdk.incubator.vector SpeciesInspector.java
java --add-modules jdk.incubator.vector SpeciesInspector
```

You may see a warning:

```text
WARNING: Using incubator modules: jdk.incubator.vector
```

This is a **normal warning**; if there are no other errors, the program still runs. For fixed 128/256/512 species, lane counts match the precomputed table. **There is no single fixed output for preferred/max across all machines**, so the lesson intentionally avoids giving assumed lane counts.

For JDK 25, 26, or 27, still enable the incubator module with `--add-modules jdk.incubator.vector` at both compile and run time; recompile and run tests on the target version. Do not use `--enable-preview` as a substitute.

## 6. Using loopBound to avoid reading past the end of an array

Problem: element-wise addition of two `int[]` arrays into an output array of the same length.

```java
static void addVector(int[] a, int[] b, int[] out) {
    if (a.length != b.length || a.length != out.length) {
        throw new IllegalArgumentException("Unequal array lengths");
    }

    VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;
    int i = 0;
    int bound = species.loopBound(a.length);

    for (; i < bound; i += species.length()) {
        IntVector va = IntVector.fromArray(species, a, i);
        IntVector vb = IntVector.fromArray(species, b, i);
        va.add(vb).intoArray(out, i);
    }

    // Tail shorter than one full vector: scalar handling.
    for (; i < a.length; i++) {
        out[i] = a[i] + b[i];
    }
}
```

`species.loopBound(n)` returns the **largest multiple of the lane count not exceeding n**, bounding the vector loop to full-element blocks.

Example with `species.length() == 8` and `n == 19`:

```text
loopBound(19) = 16

Vector block #1: indices 0..7
Vector block #2: indices 8..15
Remainder:       indices 16..18 (3 elements)
```

If the array is shorter than one vector, `loopBound` is 0 and **all** data is processed scalar. If the array is empty, both loops are skipped. General formula:

```text
bound = species.loopBound(n)
bound <= n < bound + species.length()
```

Do not optimize manually with bit masking like `n & ~(lanes - 1)` just because on familiar CPUs the lane count is a power of two. The API does not require callers to assume that for all future shapes; `loopBound` is clearer and more portable.

## 7. Using VectorMask to handle the tail

Another option is to use a **mask** on each vector load/store, eliminating the scalar loop:

```java
static void addMasked(int[] a, int[] b, int[] out) {
    if (a.length != b.length || a.length != out.length) {
        throw new IllegalArgumentException("Unequal array lengths");
    }

    VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;

    for (int i = 0; i < a.length; i += species.length()) {
        VectorMask<Integer> mask = species.indexInRange(i, a.length);

        IntVector va = IntVector.fromArray(species, a, i, mask);
        IntVector vb = IntVector.fromArray(species, b, i, mask);
        va.add(vb).intoArray(out, i, mask);
    }
}
```

With 8 lanes and 19 elements, the final pass at `i = 16` enables only three valid lanes. Lanes outside `[0, 19)` are not loaded/stored out of bounds. Calling `species.indexInRange(offset, limit)` creates a `VectorMask<Integer>` where lane `k` is valid if `offset + k` lies within the range.

**Key points to remember:**

- If `i + species.length() > array.length`, the **unmasked** `fromArray(...)` overload can throw `IndexOutOfBoundsException`.
- Arrays A, B, and out must have compatible lengths; the example validates this upfront.
- A masked load fills only valid lanes while masked-out lanes usually receive a default value; a masked store does not write to inactive lanes.
- Masking every iteration can be slower than a full-block loop + scalar tail. Choosing between them requires benchmarking, not guessing from syntax.
- For reductions/comparisons, account for how inactive lanes affect the operation and choose appropriate identity elements.

## 8. Complete lab: comparing scalar and vector

Create the file `VectorSpeciesDemo.java`:

```java
import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class VectorSpeciesDemo {
    static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static int[] scalar(int[] a, int[] b) {
        if (a.length != b.length) throw new IllegalArgumentException();
        int[] out = new int[a.length];

        for (int i = 0; i < a.length; i++) {
            out[i] = a[i] + b[i];
        }
        return out;
    }

    static int[] vector(int[] a, int[] b) {
        if (a.length != b.length) throw new IllegalArgumentException();
        int[] out = new int[a.length];
        int i = 0;

        for (; i < SPECIES.loopBound(a.length); i += SPECIES.length()) {
            IntVector x = IntVector.fromArray(SPECIES, a, i);
            IntVector y = IntVector.fromArray(SPECIES, b, i);
            x.add(y).intoArray(out, i);
        }

        for (; i < a.length; i++) {
            out[i] = a[i] + b[i];
        }
        return out;
    }

    static int[] masked(int[] a, int[] b) {
        if (a.length != b.length) throw new IllegalArgumentException();
        int[] out = new int[a.length];

        for (int i = 0; i < a.length; i += SPECIES.length()) {
            VectorMask<Integer> mask = SPECIES.indexInRange(i, a.length);
            IntVector x = IntVector.fromArray(SPECIES, a, i, mask);
            IntVector y = IntVector.fromArray(SPECIES, b, i, mask);
            x.add(y).intoArray(out, i, mask);
        }
        return out;
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11};
        int[] b = {11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1};

        int[] expected = scalar(a, b);
        int[] v = vector(a, b);
        int[] m = masked(a, b);

        if (!Arrays.equals(expected, v) || !Arrays.equals(expected, m)) {
            throw new AssertionError("Different results");
        }

        System.out.println("Species: " + SPECIES);
        System.out.println("Lanes: " + SPECIES.length());
        System.out.println("Values: " + Arrays.toString(v));
        System.out.println("Scalar/vector/masked agree.");
    }
}
```

Run on JDK 24:

```bash
javac --add-modules jdk.incubator.vector VectorSpeciesDemo.java
java --add-modules jdk.incubator.vector VectorSpeciesDemo
```

Two CPU-independent output lines:

```text
Values: [12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12]
Scalar/vector/masked agree.
```

The species name and lane count on the remaining lines are **platform-dependent**. With an 11-element array, carefully inspect cases of 4, 8, and 16 lanes as well as empty inputs. The example uses `int` to match primitive overflow rules cleanly; for `float`/`double`, you must also test NaN, Infinity, -0.0, and calculations that may change rounding order.

## 9. Easily confused distinctions

| Concept | Does NOT mean |
|---|---|
| `species.length()` | Byte size of the vector; use `vectorByteSize()` for that. |
| `SPECIES_PREFERRED` | A fixed lane count across all CPUs. |
| `SPECIES_MAX` | Always the fastest species. |
| `SPECIES_512` | Proof that the CPU/JVM executes 512-bit SIMD instructions. |
| SIMD | Using multiple CPU cores or virtual threads; SIMD operates in parallel across **lanes** of a vector. |
| Same `int` type | Same species: vector shape/width also matters. |
| Having `jdk.incubator.vector` | Having a Java SE stable API; it is still an **incubator**. |

Most lane-wise vector operations require **two vectors of the same species**. For example, `IntVector.SPECIES_128` and `IntVector.SPECIES_256` cannot be mixed directly in `add` as if they had the same lane count. When you truly must change type or shape, read the documentation for `withShape`, `withLanes`, `convertShape`, and `reinterpretShape`, and check widening/narrowing rules, padding, and part numbers. For adding two same-typed arrays as in this lesson, using **one common species** for both load and store is clearest.

## 10. Choosing a species for performance and deployability

Recommended workflow:

1. **Write a correct scalar baseline**, including size validation, overflow handling, or special values.
2. Use `SPECIES_PREFERRED` and write the loop in terms of `species.length()`.
3. Test arrays of lengths `0`, `1`, `lanes - 1`, `lanes`, `lanes + 1`, multiple blocks, and large datasets. Compare against scalar results.
4. Measure using **JMH** with sufficient warmup, forks, and realistic input sizes. Avoid measuring with a single `System.nanoTime()` or benchmarks that fail to consume outputs, which the JIT can eliminate.
5. Once you have a baseline, try fixed species and `SPECIES_MAX`; measure on the **target CPU**, not just the developer machine.
6. Consider locality/cache, throughput, mask/shuffle/conversion/reduction overhead, JIT behavior, and x86-64/AArch64 compatibility.
7. Test JDK 25–27 upgrades: incubators do not promise binary/source stability. Maintain scalar code or a compatible baseline if your product must support multiple JDKs.

The API has a **scalar fallback** when hardware/JIT cannot emit optimal native instructions. Even on CPUs with AVX/NEON, an operation that is not vectorized effectively can still be slower than a simple scalar loop. **Do not infer from vector width that performance scales linearly with lane count.**

## 11. Common errors

| Symptom | Cause and resolution |
|---|---|
| `package jdk.incubator.vector is not visible` | Missing `--add-modules jdk.incubator.vector` on `javac`. |
| `NoClassDefFoundError` or module not found at runtime | Must pass `--add-modules` to `java` as well; verify module presence in runtime with `java --list-modules`. |
| `Using incubator modules` warning | Normal; the API is still in the incubator stage. |
| Passing `--enable-preview` fails to compile | Preview and incubator are different; `--add-modules` is needed. |
| `IndexOutOfBoundsException` on the final block | Loading/storing a full lane count when only a few elements remain; use `loopBound` + tail or a mask. |
| Fast on machine A, slow on machine B | Different preferred/max species, SIMD instructions, JIT, or cache; benchmark on both. |
| Fixing `SPECIES_512` to speed up has no effect | Wide shape does not guarantee CPU native instruction support; try preferred and profile. |
| Results diverge when switching `int` to `float` | Differences due to precision and operation ordering; use a proper floating-point test suite. |
| Mixing vectors with different shapes | Lane-wise ops typically require the same species; share a species or convert shapes with the right API. |
| Using `length()` instead of byte size | Call `vectorByteSize()` or compute `vectorBitSize()/8`. |
| Code compiles on JDK 24 but fails on another JDK | Module is still incubating and API can change; compile and test per supported JDK. |

## 12. Exercises and checklist

**Exercises:**

1. Run `SpeciesInspector` on your machine and compare the lane counts of `SPECIES_PREFERRED` and `SPECIES_MAX`. Are they the same? What **cannot** be inferred solely from those two lane counts?
2. For a 256-bit shape, calculate the lane counts for `byte`, `int`, and `double`.
3. Given `species.length() = 8` and a 25-element array, determine `loopBound` and the tail. Repeat for 0, 1, 8, 16, and 17 elements.
4. Change `SPECIES_PREFERRED` to `SPECIES_128` in the demo and verify results still match scalar.
5. Use a masked loop instead of a scalar tail, testing lengths shorter than the lane count to see how `indexInRange` behaves.
6. Compare the timings of scalar, preferred + scalar tail, and preferred + mask using JMH. Draw conclusions only after checking JIT warmup and correctness.
7. Recompile the code on Java 27 and verify `--add-modules jdk.incubator.vector` is still needed; compare JEP 489 and JEP 537.

**Completion checklist:**

- [ ] Understand that a species combines lane type and shape.
- [ ] Can compute `length() = vectorBitSize()/elementSize()`.
- [ ] Distinguish `SPECIES_PREFERRED`, `SPECIES_MAX`, and fixed species.
- [ ] Write loops using `loopBound` and safe tail handling.
- [ ] Know how to use `VectorMask` with `indexInRange`.
- [ ] Never hardcode lane counts across machines.
- [ ] Understand that SIMD differs from multithreading and can run via scalar fallback.
- [ ] Remember **Java 27 is still incubating** and requires `--add-modules` rather than just `--enable-preview`.
- [ ] Test on the exact target JDK/CPU before claiming speedup.

## Official references

1. [OpenJDK — JEP 489: Vector API (Ninth Incubator)](https://openjdk.org/jeps/489) — JDK 24 status.
2. [Oracle Java 24 — VectorSpecies](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — species, length, shape, elementSize, loopBound, indexInRange.
3. [Oracle Java 24 — Vector package](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — SIMD, code examples, and performance notes.
4. [Oracle Java 24 — IntVector](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — preferred/max/fixed species and lane-wise operations.
5. [Oracle Java 24 — VectorShape](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html) — defined shapes.
6. [Oracle Java 24 — VectorMask](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html) — masks and valid lanes.
7. [Oracle Java 24 — Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — confirms Vector API Ninth Incubator.
8. [OpenJDK — JEP 508](https://openjdk.org/jeps/508), [JEP 529](https://openjdk.org/jeps/529), [JEP 537](https://openjdk.org/jeps/537) — continued incubation in Java 25, 26, and 27.
9. [Oracle Java 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — JEP 537 Twelfth Incubator.
10. [Oracle Java 27 — Vector package](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — API in newer JDKs.

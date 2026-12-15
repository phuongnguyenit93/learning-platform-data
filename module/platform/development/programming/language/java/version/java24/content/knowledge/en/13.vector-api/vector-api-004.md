# Load, Store, and Operations with IntVector, FloatVector, or DoubleVector

> **Chapter:** Vector API — part of the **JAVA_VERSION_JAVA24** module. This lesson guides you through loading data from arrays (*load*), performing operations across multiple lanes, and writing results back to arrays (*store*) with `IntVector`, `FloatVector`, and `DoubleVector`. This is a computational optimization topic when evaluating newer JDKs, alongside Stream Gatherers, the Class-File API, virtual threads, AOT, and cryptographic APIs. The focus is on **correctness, remainder handling, performance limits, and version upgradeability**.

**Current status — November 2026:** The Vector API resides in the **`jdk.incubator.vector`** module and **remains an incubator API**, not a standardized Java SE API. JDK 24 carries **JEP 489 (Ninth Incubator)**; JDK 25 has JEP 508 (Tenth), JDK 26 has JEP 529 (Eleventh), and JDK 27 has JEP 537 (Twelfth). The concepts of load/store, species, lane-wise operations, and masks remain useful; however, **`--add-modules jdk.incubator.vector`** is required, and incubator APIs may change or be removed in later releases. **Do not use `--enable-preview` solely to run the Vector API.**

## 1. Lesson objectives

After completing this lesson, you will be able to:

1. Explain vectors, lanes, SIMD, and `VectorSpecies<T>`; understand why lane counts should not be fixed across all CPUs.
2. Load from `int[]`/`float[]`/`double[]` using `fromArray(...)` and write results using `intoArray(...)`.
3. Use `IntVector.add(...)`, `FloatVector.mul(...)`, `DoubleVector.mul(...).add(...)` and distinguish vector operations from scalar operations.
4. Handle arrays whose length is **not divisible** by the lane count using **`loopBound` + scalar tail** or **`VectorMask`**.
5. Understand the mechanics of masked load, masked store, and masked arithmetic without confusing their effects.
6. Compile/run examples on JDK 24–27 with the proper module options and verify results against a scalar version.
7. Recognize integer arithmetic limits, floating-point precision, memory load/store costs, and the fact that speedup is not guaranteed.

**Prerequisites:** Java primitive arrays, `for` loops, `+`, `*` operators, and `javac`/`java` commands.

## 2. From scalar operations to SIMD

**Scalar:** A Java statement expresses an operation on a single pair of values:

~~~java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] + b[i];
}
~~~

**Vector:** A vector object represents **multiple values of the same primitive type** in positions called *lanes*. The expression `va.add(vb)` expresses independent addition on each pair of lanes.

~~~text
a:       [  1 |  2 |  3 |  4 ]
          +    +    +    +
b:       [ 10 | 20 | 30 | 40 ]
          ↓    ↓    ↓    ↓
result:  [ 11 | 22 | 33 | 44 ]
~~~

The diagram uses **4 lanes purely for illustration**; it does not claim every CPU uses 4 lanes. When supported by the JVM and hardware, the JIT compiler can map such operations to **SIMD instructions** (Single Instruction, Multiple Data). When a specific operation or vector shape is unsupported, the API can still use a scalar implementation, so **using the Vector API does not mean it is always faster than a regular loop**.

~~~mermaid
flowchart LR
    A["Primitive array"] --> B["fromArray<br/>LOAD"]
    B --> C["IntVector / FloatVector / DoubleVector"]
    C --> D["add, mul, div,<br/>lanewise, compare"]
    D --> E["Result vector"]
    E --> F["intoArray<br/>STORE"]
    F --> G["Result array"]
~~~

### The three vector types in this lesson

| Vector type | Lane type | Common source | Example operations |
|---|---|---|---|
| `IntVector` | `int` (32-bit signed) | `int[]` | Add counts, subtract, multiply, bitwise ops |
| `FloatVector` | `float` (32-bit IEEE 754) | `float[]` | Multiply coefficients, add, divide, process measurement data |
| `DoubleVector` | `double` (64-bit IEEE 754) | `double[]` | Linear transforms, calculations needing double precision |

Other vector types such as `ByteVector`, `ShortVector`, and `LongVector` also exist in the module, but these three types clarify the shared load/store principles across primitive types.

## 3. Configuring the JDK and incubator module

Check the compiler and runtime in use:

~~~shell
java --version
javac --version
java --list-modules
~~~

In the module list of a JDK supporting the Vector API, you will see an entry named `jdk.incubator.vector` (with a version number).

| JDK | JEP | Status |
|---|---|---|
| Java 24 | **489** | Ninth Incubator |
| Java 25 | **508** | Tenth Incubator |
| Java 26 | **529** | Eleventh Incubator |
| Java 27 | **537** | Twelfth Incubator |

On JDK 24 and later, when writing code that imports `jdk.incubator.vector.*` in the **unnamed module**, add this module at both compile **and** run time:

~~~shell
javac --add-modules jdk.incubator.vector VectorArrayOps.java
java --add-modules jdk.incubator.vector VectorArrayOps
~~~

If launching source code directly:

~~~shell
java --add-modules jdk.incubator.vector VectorArrayOps.java
~~~

The message `warning: using incubating module(s): jdk.incubator.vector` during compile/run is **normal**: it reminds you that the API is not yet a stable contract. Do not try to fix it by removing imports or adding `--enable-preview`. If `module not found` occurs, check the installed **JDK version, distribution, and Java runtime image**.

For **named module** applications, `module-info.java` needs the dependency:

~~~java
module example.vector {
    requires jdk.incubator.vector;
}
~~~

This is a **different** configuration from a single-file example without `module-info.java`. Applications using `jlink` must verify whether the incubator module is included in the runtime image.

**Upgrade decision:** Java 25 LTS does not standardize the Vector API. Incubating APIs can change in later releases, so depend on it directly only when the runtime environment is controlled and a clear testing/migration policy is in place.

## 4. VectorSpecies: choosing a shape instead of hardcoding lane count

Create a species for each type:

~~~java
import jdk.incubator.vector.*;

VectorSpecies<Integer> ints = IntVector.SPECIES_PREFERRED;
VectorSpecies<Float> floats = FloatVector.SPECIES_PREFERRED;
VectorSpecies<Double> doubles = DoubleVector.SPECIES_PREFERRED;

System.out.println("Int lanes: " + ints.length());
System.out.println("Float lanes: " + floats.length());
System.out.println("Double lanes: " + doubles.length());
~~~

This is an **illustrative snippet placed inside a Java method**, not a standalone `.java` file.

`VectorSpecies<T>` describes a combination of:

- **Element type** (`int`, `float`, `double`...).
- **Vector shape** (number of bits/lanes chosen by the JVM).
- **Lane count**, via `species.length()`.

`SPECIES_PREFERRED` is the JVM's recommended choice based on the execution platform, helping code adapt well across CPUs. For example, the same program may use different lane counts on different hardware. You should not assume `SPECIES_PREFERRED` is 128 or 256 bits in every environment.

| API | Purpose |
|---|---|
| `IntVector.SPECIES_PREFERRED` | Preferred species for `int`. |
| `FloatVector.SPECIES_PREFERRED` | Preferred species for `float`. |
| `DoubleVector.SPECIES_PREFERRED` | Preferred species for `double`. |
| `species.length()` | Number of primitive elements in one vector. |
| `species.loopBound(n)` | End boundary of the array portion processed in full vectors. |
| `species.indexInRange(i, n)` | Mask indicating which lanes correspond to valid array indices. |
| `species.vectorBitSize()` | Size of the vector shape in bits. |

**Note on `loopBound`:** For non-negative `n`, the result is the **largest multiple of the lane count not exceeding `n`**. The remainder can be handled with a scalar loop. This is safer than manually writing bit-mask formulas assuming every vector has a power-of-2 lane count.

## 5. Load and store: from array to vector and back

A vector processing loop typically has three steps:

~~~java
IntVector va = IntVector.fromArray(species, a, i); // load
IntVector vb = IntVector.fromArray(species, b, i); // load
IntVector sum = va.add(vb);                         // compute
sum.intoArray(result, i);                           // store
~~~

Exact semantics:

- `fromArray(species, array, offset)` reads **`species.length()` consecutive elements** from the array, starting at `offset`, in lane order.
- `va.add(vb)` adds lane-wise; it does not directly mutate the source arrays.
- `intoArray(result, offset)` writes **each result lane** to the destination array starting at `offset`.
- Vectors are **value-based/immutable** by usage contract; `add` returns a new result vector without modifying the lanes of `va` or `vb`.

**Mandatory condition:** For the **unmasked** variant, both `offset` and every `offset + lane` must be valid array indices. If trailing elements are missing, Java throws `IndexOutOfBoundsException`; the API does not automatically shrink the lane count on the final pass.

## 6. IntVector: adding two arrays with a scalar tail for the remainder

This is a common and optimization-friendly approach: use full vectors for the main body, then a scalar loop for the few remaining elements.

~~~java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class IntVectorAddition {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static int[] add(int[] a, int[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("Arrays differ in length");
        }

        int[] result = new int[a.length];
        int i = 0;
        int vectorEnd = SPECIES.loopBound(a.length);

        for (; i < vectorEnd; i += SPECIES.length()) {
            IntVector left = IntVector.fromArray(SPECIES, a, i);
            IntVector right = IntVector.fromArray(SPECIES, b, i);
            left.add(right).intoArray(result, i);
        }

        for (; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }
}
~~~

The snippet above illustrates a **method inside a class**, without needing a separate runnable file. Section 9 provides a complete program covering all three vector types.

### Why can't we omit the second loop?

Suppose a CPU/JVM uses `SPECIES.length() = 4` (for illustration only) and the array has 10 elements:

| Iteration | Start `i` | Processed |
|---|---:|---|
| Vector 1 | `0` | Indices `0..3` |
| Vector 2 | `4` | Indices `4..7` |
| Scalar tail | `8` and `9` | Two remaining elements |

`SPECIES.loopBound(10)` is `8` when length equals `4`. The segment `[8, 9]` is not accessed by unmasked `fromArray`, because the remaining element count is less than a full vector.

### Integer semantics

`IntVector.add` performs lane-wise Java `int` addition. 32-bit overflow **wraps around** just like `a[i] + b[i]`; it does not automatically throw an error like `Math.addExact`.

~~~java
int a = Integer.MAX_VALUE;
int b = 1;
System.out.println(a + b);  // -2147483648
~~~

When processing revenue, quantities, or data where overflow is unacceptable, you must design a data-type/range-checking strategy or use `long`/`BigInteger` as appropriate. Do not treat the Vector API as an automatic arithmetic error detector.

## 7. FloatVector: masked load/store for non-lane-aligned arrays

Instead of handling the remainder in scalar code, you can **create a mask** for every iteration, where the last pass enables only lanes corresponding to valid array indices.

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class FloatVectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static float[] multiply(float[] a, float[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("Arrays differ in length");
        }

        float[] result = new float[a.length];

        for (int i = 0; i < a.length; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);

            FloatVector left = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector right = FloatVector.fromArray(SPECIES, b, i, mask);
            FloatVector product = left.mul(right);
            product.intoArray(result, i, mask);
        }
        return result;
    }
}
~~~

At the end of the array, lanes where the mask is `false` are handled specially:

- **Masked load** `fromArray(..., mask)`: disabled lanes receive the default value `0.0f`; out-of-bounds array slots are not accessed.
- **`left.mul(right)`** in the example above still executes across the vector's lanes, including lanes loaded as `0.0f`. This is safe here because invalid lane results **are not stored**.
- **Masked store** `intoArray(..., mask)`: writes only enabled lanes; disabled lanes **do not modify** destination array elements and do not require valid array indices.

Example assuming a 4-lane vector with only 2 elements left to process:

~~~text
Remaining data: [ 5.0 | 6.0 ]
Mask:           [  T  |  T  |  F  |  F  ]
Masked load:    [ 5.0 | 6.0 | 0.0 | 0.0 ]
Masked store:    write write skip  skip
~~~

**Do not omit the mask on store at the end of the loop**, even if you masked on load. If you call unmasked `intoArray(result, i)` when elements are missing, you can still get `IndexOutOfBoundsException`.

## 8. DoubleVector: linear transformation with multiplication and addition

Suppose each measurement `x` needs to be transformed into `y = 2*x + 1`. With `DoubleVector`:

~~~java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class DoubleVectorAffine {
    private static final VectorSpecies<Double> SPECIES =
            DoubleVector.SPECIES_PREFERRED;

    static double[] transform(double[] values, double scale, double offset) {
        double[] result = new double[values.length];

        for (int i = 0; i < values.length; i += SPECIES.length()) {
            VectorMask<Double> mask = SPECIES.indexInRange(i, values.length);

            DoubleVector data =
                    DoubleVector.fromArray(SPECIES, values, i, mask);

            DoubleVector updated = data.mul(scale).add(offset);
            updated.intoArray(result, i, mask);
        }
        return result;
    }
}
~~~

`mul(scale)` and `add(offset)` use **scalar broadcast**: the `scale`/`offset` coefficient is applied to every lane. There is no need to manually create a `double[]` repeating the same coefficient for vector multiplication.

The operation can also be written using operator tokens:

~~~java
import jdk.incubator.vector.VectorOperators;

// Inside a method that already has DoubleVector data:
DoubleVector result = data.lanewise(VectorOperators.MUL, 2.0)
                          .lanewise(VectorOperators.ADD, 1.0);
~~~

This is an **illustrative code snippet**, not a standalone Java file. Tokens like `VectorOperators.ADD`, `MUL`, `DIV`, and many other operators let you select lane-wise operations via a uniform API.

### Floating-point requires dedicated verification

`FloatVector` and `DoubleVector` operate on Java IEEE 754 floating-point numbers:

- `+0.0` and `-0.0` differ in sign bit representation; be careful when handling zero.
- `NaN` and ±Infinity can arise in division or when input data contains special values.
- `DoubleVector.div(...)` follows floating-point division: dividing by 0.0 typically produces infinity or NaN, **without throwing ArithmeticException** like integer division by 0.
- `fma(...)` is fused multiply-add, which **can produce slightly different results** than separate `mul(...).add(...)` due to rounding. Do not rewrite expressions automatically if the system requires bitwise matching.
- Reordering summation of many floating-point numbers can cause differences due to rounding; vectorizing a `sum` reduction requires checking tolerance and reproducibility.

The main examples use simple numbers for easy inspection. For scientific data or financial analytics, **define error tolerance criteria** before accepting a performance optimization.

## 9. Complete program: IntVector, FloatVector, DoubleVector

Create a single file **`VectorArrayOps.java`**. The example below compiles with the incubator API of **JDK 24–27** when adding `jdk.incubator.vector`:

~~~java
import java.util.Arrays;

import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class VectorArrayOps {
    private static final VectorSpecies<Integer> INTS =
            IntVector.SPECIES_PREFERRED;
    private static final VectorSpecies<Float> FLOATS =
            FloatVector.SPECIES_PREFERRED;
    private static final VectorSpecies<Double> DOUBLES =
            DoubleVector.SPECIES_PREFERRED;

    // Strategy 1: full vectors, followed by a scalar tail.
    static int[] addInts(int[] a, int[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("int arrays differ in length");
        }

        int[] result = new int[a.length];
        int i = 0;
        int limit = INTS.loopBound(a.length);

        for (; i < limit; i += INTS.length()) {
            IntVector left = IntVector.fromArray(INTS, a, i);
            IntVector right = IntVector.fromArray(INTS, b, i);
            left.add(right).intoArray(result, i);
        }
        for (; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
        return result;
    }

    // Strategy 2: use a mask for trailing array elements.
    static float[] multiplyFloats(float[] a, float[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("float arrays differ in length");
        }

        float[] result = new float[a.length];

        for (int i = 0; i < a.length; i += FLOATS.length()) {
            VectorMask<Float> mask = FLOATS.indexInRange(i, a.length);
            FloatVector left = FloatVector.fromArray(FLOATS, a, i, mask);
            FloatVector right = FloatVector.fromArray(FLOATS, b, i, mask);
            left.mul(right).intoArray(result, i, mask);
        }
        return result;
    }

    // Strategy 3: DoubleVector with scalar broadcast and mask.
    static double[] scaleAndShift(double[] a, double scale, double bias) {
        double[] result = new double[a.length];

        for (int i = 0; i < a.length; i += DOUBLES.length()) {
            VectorMask<Double> mask = DOUBLES.indexInRange(i, a.length);
            DoubleVector values =
                    DoubleVector.fromArray(DOUBLES, a, i, mask);
            DoubleVector transformed = values.mul(scale).add(bias);
            transformed.intoArray(result, i, mask);
        }
        return result;
    }

    public static void main(String[] args) {
        int[] intsA = {-3, 2, 3, 4, 5, 6, 7, 8, 9};
        int[] intsB = {10, 20, 30, 40, 50, 60, 70, 80, 90};
        float[] floatsA = {1f, -2f, 0.5f, 4f, 5f, 6f, 7f, 8f, 9f};
        float[] floatsB = {2f, 3f, 4f, 1f, 0.5f, -1f, 2f, 2f, 3f};
        double[] doubles = {1.0, 2.0, -3.0, 0.5, 4.0};

        System.out.println("IntVector    : "
                + Arrays.toString(addInts(intsA, intsB)));
        System.out.println("FloatVector  : "
                + Arrays.toString(multiplyFloats(floatsA, floatsB)));
        System.out.println("DoubleVector : "
                + Arrays.toString(scaleAndShift(doubles, 2.0, 1.0)));
    }
}
~~~

Run:

~~~shell
javac --add-modules jdk.incubator.vector VectorArrayOps.java
java --add-modules jdk.incubator.vector VectorArrayOps
~~~

After the incubator notices (if printed by the JDK), the program output will be:

~~~text
IntVector    : [7, 22, 33, 44, 55, 66, 77, 88, 99]
FloatVector  : [2.0, -6.0, 2.0, 4.0, 2.5, -6.0, 14.0, 16.0, 27.0]
DoubleVector : [3.0, 5.0, -5.0, 2.0, 9.0]
~~~

The array lengths in the example were chosen **independently of the lane count** on the learner's machine. If `SPECIES.length()` is greater than or equal to the array length, the `IntVector` part may run **entirely through the scalar tail**, while the masked parts run a single vector with enabled lanes equal to the array length. On other CPUs, the program may iterate across multiple vector passes; **the result must still be right**.

## 10. Distinguishing three mask uses

This is a common point of confusion when writing end-of-array operations. A mask is a logical bit set specifying enabled/disabled lanes:

| Operation | Lane with mask = `true` | Lane with mask = `false` |
|---|---|---|
| `FloatVector.fromArray(species, a, i, mask)` | Reads the array element at the corresponding lane. | Does not read the array; the new lane takes the default `+0.0f`. |
| `DoubleVector.fromArray(species, a, i, mask)` | Reads the valid array element. | Does not read the array; the new lane takes the default `+0.0d`. |
| `vector.intoArray(a, i, mask)` | Writes the lane value into the array. | **Does not write**, leaving any existing array element unchanged. |
| `left.add(right, mask)` | Performs addition on the lane. | Operation is skipped; result keeps the corresponding lane of **`left`**. |
| `left.mul(right, mask)` | Performs multiplication on the lane. | Result keeps the corresponding lane of **`left`**. |

Lane-wise illustration:

~~~text
left:       [2,  4,  6,  8]
right:      [1,  1,  1,  1]
mask:       [T,  F,  T,  F]

left.add(right, mask)
       =>   [3,  4,  7,  8]
             +  keep +  keep
~~~

**Distinguish two goals:** Load/store masks are typically for **protecting remainders and valid indices**. Arithmetic operation masks are for **selecting which lanes perform the operation**, which can support conditional business logic. An arithmetic operator mask cannot automatically protect an earlier load/store operation.

## 11. When to use a masked tail vs. a scalar tail?

Both strategies are valid and documented in the official `jdk.incubator.vector` Javadoc.

| Criterion | `loopBound` + scalar tail | `indexInRange` + masked load/store |
|---|---|---|
| Main processing loop | Unmasked; each pass is a full-lane vector. | Typically uses a mask on every pass (or only the final pass). |
| End-of-array remainder | Scalar `for` loop. | Mask enables only lanes with data. |
| Source code | Multiple loop sections, easy to understand. | One uniform loop for the whole array. |
| Index checks | `loopBound` guarantees the vector part has full data. | Mask blocks invalid lanes on load/store. |
| Performance | Can reduce mask overhead in the main loop. | Can be more concise; overhead/optimization depends on CPU/JIT. |
| When to use | Large arrays, simple operations. | Uniform code desired, lots of conditionals/masks, or flexible remainders. |

A hybrid optimization is possible:

~~~java
int i = 0;
int bound = species.loopBound(n);

for (; i < bound; i += species.length()) {
    // UNMASKED load, compute, store
}

if (i < n) {
    // Use species.indexInRange(i, n) for ONLY the final pass.
}
~~~

This is a **structural pattern**, not standalone compilable code. You must use the `species` matching the vector type being processed and pass the corresponding mask to both masked load and masked store.

**Empty array case:** `n = 0`; neither the vector loop nor the tail runs, and the result is an empty array. Do not manually run a vector iteration at `i=0` calling unmasked `fromArray` on an empty array.

## 12. Verifying correctness with a scalar version

Vectorization is only useful when the **result is correct**. First write or keep a scalar path as a test baseline:

~~~java
static int[] scalarAddInts(int[] a, int[] b) {
    if (a.length != b.length) {
        throw new IllegalArgumentException("different lengths");
    }
    int[] r = new int[a.length];
    for (int i = 0; i < a.length; i++) {
        r[i] = a[i] + b[i];
    }
    return r;
}

static float[] scalarMultiplyFloats(float[] a, float[] b) {
    if (a.length != b.length) {
        throw new IllegalArgumentException("different lengths");
    }
    float[] r = new float[a.length];
    for (int i = 0; i < a.length; i++) {
        r[i] = a[i] * b[i];
    }
    return r;
}

static double[] scalarScaleAndShift(double[] a, double scale, double bias) {
    double[] r = new double[a.length];
    for (int i = 0; i < a.length; i++) {
        r[i] = a[i] * scale + bias;
    }
    return r;
}
~~~

These are **methods** that can be added to the `VectorArrayOps` class. For the simple datasets in the main example, `Arrays.equals` can compare arrays. For complex floating-point datasets, establish clear standards for tolerance, NaN, ±Infinity, signed zero, and bitwise outcomes; do not rely solely on vague "approximately equal" checks if business logic demands exactness.

### Mandatory test cases

| Case | Objective |
|---|---|
| `n = 0` | No array access and returns an empty result. |
| `n = 1` | Smallest remainder. |
| `n = species.length() - 1` | Mask/tail has nearly a full vector, still short of lanes. |
| `n = species.length()` | Exactly one complete vector. |
| `n = species.length() + 1` | One full vector + one remainder element. |
| `n = 3*species.length() + 2` | Multiple passes and a remainder. |
| Two arrays of different lengths | Throws input validation error; does not read out of bounds. |
| `Integer.MAX_VALUE` plus `1` | Confirms `int` overflow policy. |
| `Float.NaN`, ±Infinity, `-0.0f` | Checks floating-point rules. |
| Large random data with multiple seeds | Compares against scalar across different CPU/JVM configurations. |

Tests use `species.length()` at runtime instead of hardcoding `8` or `16`. This is important because **the vector length is chosen by the JVM**.

### Checking with a quick snippet

~~~java
import java.util.Arrays;

int[] a = {1, 2, 3};
int[] b = {10, 20, 30};

// Snippet inside main/test; VectorArrayOps already compiled:
int[] expected = {11, 22, 33};
int[] actual = VectorArrayOps.addInts(a, b);

if (!Arrays.equals(expected, actual)) {
    throw new AssertionError("Vector result mismatch");
}
~~~

For `float`/`double`, you cannot necessarily compare all random inputs bit-by-bit when changing operation order or using FMA. **Define the semantics to preserve before optimizing.**

## 13. Pitfalls during load, store, and computation

| Symptom | Cause | Resolution |
|---|---|---|
| `package jdk.incubator.vector is not visible` | Module not added during compilation. | `javac --add-modules jdk.incubator.vector ...`. |
| `NoClassDefFoundError` or module unresolved at runtime | Missing module at runtime. | `java --add-modules jdk.incubator.vector ...`, check JDK/runtime image. |
| `warning: using incubating module(s)` | API is not yet standardized. | Understand it is an intentional warning; do not replace with preview flags. |
| `IndexOutOfBoundsException` on final pass | Unmasked `fromArray/intoArray` used when array lacks elements. | Use `loopBound` and scalar tail or masked load/store. |
| End-of-array results wrong / not written | Store mask does not enable all real lanes. | Use `species.indexInRange(i, n)`, do not build an incorrect fixed mask. |
| Input array mutated unexpectedly | Stored into source array by mistake or shared input/output. | Check `intoArray` target; allocate a separate result array when needed. |
| Two vectors incompatible | Different lane types or species/shapes. | Use the same `VectorSpecies<T>` for operands of the same operation. |
| `int[]` passed into `FloatVector.fromArray` | API is strongly typed by primitive element type. | Choose `IntVector` or convert data intentionally, do not raw-cast. |
| `int` overflow undetected | `IntVector.add` follows `int` addition with wraparound. | Use checks/range policies or an appropriate numeric type. |
| `float/double` results differ from another optimization | Rounding, operation order, FMA, NaN/signed zero. | Check precision requirements and the operations used. |
| Runs correctly but slower than scalar | Small data, JIT not warmed up, vector not intrinsified, memory-bound, or overhead. | Benchmark on target CPU/JDK, including scalar already auto-vectorized by JVM. |
| Fails to build on newer JDK even though older JDK source ran | Incubator makes no long-term API/binary compatibility promise. | Pin target JDK, check that JDK's Javadoc, and retest on upgrade. |

### Why is `Math.addExact` different from vector addition?

`Math.addExact(a, b)` throws an error when `int` overflows. In contrast, `IntVector.add` performs lane-wise addition with default `int` semantics. If overflow detection **on every lane** is required, you cannot replace `Math.addExact` with `IntVector.add` without extra checking logic. You can choose scalar execution for paths needing strict overflow control, or build explicit vector checks and verify them thoroughly.

### Why doesn't floating-point division throw an error like integer division?

`FloatVector.div`/`DoubleVector.div` handle IEEE 754 values just like scalar `float`/`double`. With a non-zero dividend and divisor `0.0`, the result is usually ±Infinity; `0.0/0.0` yields NaN. If your application must forbid division by 0, validate inputs **before** dividing rather than expecting `ArithmeticException`.

## 14. Real-world performance and how to test it

The Vector API lets you express SIMD intent clearly, but **cannot guarantee a fixed speedup multiplier**:

- **CPU/JIT:** vector width and instruction sets like AVX, NEON, SVE; operations without matching intrinsics may use scalar fallback.
- **Data length:** for very small arrays, species/mask setup and JIT warmup overhead can outweigh benefits.
- **Memory bandwidth:** if most time is spent reading/writing arrays, SIMD cannot exceed bandwidth limits.
- **GC/boxing:** the Vector API works with primitive arrays; avoid boxing individual values into `Integer`/`Float`/`Double` inside hot loops.
- **Auto-vectorization:** the JIT can already vectorize some scalar loops. Benchmarks must compare against a **well-optimized** scalar version, not an intentionally poor loop.
- **Incubator API differences:** can vary across JDK releases; an optimization beneficial on JDK 24/CPU A is not guaranteed to behave the same on JDK 27/CPU B.

To measure fairly, use a tool like **JMH** with warmup and multiple iterations, parameterize array sizes, prevent benchmarks from dropping results via dead-code elimination, and record JVM flags/CPU. Verify correctness **before** benchmarking. Correctness tests can use multiple `n = species.length() ± 1` combinations to catch tail bugs.

**Production integration:** For long-lived code supporting multiple JDKs, wrap Vector API logic behind a simple interface, for example:

~~~java
interface ArrayMath {
    int[] add(int[] a, int[] b);
}
~~~

You can maintain a pure-Java scalar fallback alongside an incubator version built/packaged intentionally for tested runtimes. **Do not** load the incubator version on a runtime without the module and expect it to work normally. Packaging/module resolution design and test suites must be addressed at deployment time.

## 15. Practice exercises

1. **Basic load/store:** Use `IntVector.fromArray` to read a vector from `int[]` and `intoArray` to write to another array. Predict lane order and verify.
2. **Remainder:** Write `addInts` using `loopBound`, then a variant using `indexInRange` on **every** iteration. Compare results for lengths `0`, `1`, and `species.length()+1`.
3. **Masked load/store:** Create a target array pre-filled with `-1f`, write only a few lanes using `VectorMask<Float>`, and verify unselected slots remain `-1f`.
4. **Float array multiplication:** Write `FloatVector.mul` with a mask and compare against scalar `a[i] * b[i]` on negative values, zeros, and an array tail.
5. **Double transform:** Use `DoubleVector.mul(2.0).add(1.0)`, then replace with `lanewise(VectorOperators.MUL, 2.0).lanewise(VectorOperators.ADD, 1.0)`. Verify outputs.
6. **Division:** Use `DoubleVector.div` and test inputs containing `0.0`, `-0.0`, `NaN`, and `Infinity`. Describe results per IEEE 754.
7. **Overflow:** Test `Integer.MAX_VALUE + 1` in both scalar and vector versions, then explain why an overflow policy is required if this represents business data.
8. **Multi-CPU:** Print `SPECIES_PREFERRED.length()` for the three types on two different machines or JVM environments (if available). Write no tests depending on a fixed lane count.
9. **Speed verification:** Benchmark scalar and vector on small/medium/large arrays; explain why an already-optimized scalar loop can sometimes perform comparably or faster.
10. **Upgrades:** Write compile/run commands for JDK 24 and JDK 27; explain why **both use `--add-modules`** and why `jdk.incubator.vector` cannot yet be considered a standard API.

**Completion criteria:** You can independently write a **load → lane-wise operation → store** pipeline for `IntVector`, `FloatVector`, and `DoubleVector`, handle remainders cleanly without out-of-bounds array indexing, understand the difference between load/store masks and arithmetic masks, and state the **incubator** status and acceleration limits of the API.

## 16. Official references

1. Oracle, [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — confirms **JEP 489: Vector API (Ninth Incubator)**.
2. OpenJDK, [JEP 489: Vector API (Ninth Incubator)](https://openjdk.org/jeps/489) — goals and roadmap for Vector API in Java 24.
3. Oracle, [`jdk.incubator.vector` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — SIMD, species, masked load/store, `loopBound`, vector/scalar tail examples, and performance notes.
4. Oracle, [`IntVector` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — `fromArray`, `intoArray`, `add`, and `int`-lane operations.
5. Oracle, [`FloatVector` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html) — masked load/store, `mul`, floating-point operations.
6. Oracle, [`DoubleVector` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/DoubleVector.html) — `mul`, `add`, `div`, scalar broadcast.
7. Oracle, [`VectorSpecies` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — `length`, `loopBound`, `indexInRange`, and shape.
8. Oracle, [JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html) — JEP 508 (Tenth Incubator).
9. Oracle, [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — JEP 529 (Eleventh Incubator).
10. Oracle, [JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — JEP 537 (Twelfth Incubator), confirming the Vector API remains incubating.

> **Maintenance note:** The `jdk.incubator.vector` API docs carry the label **“Incubating Feature. Will be removed in a future release.”** This is a standard warning about the experimental nature of incubators, **not an indication that the API has disappeared from Java 27**. Always verify against your actual JDK version before choosing a long-term release strategy.

# VectorSpecies, VectorShape, and Element Types

*API status verified as of 27/11/2026.*

The Vector API expresses SIMD (Single Instruction, Multiple Data) computations: a single vector instruction processes multiple values of the same type across the lanes of a vector. Three concepts determine how a vector is laid out: **element type**, **vector shape**, and **species**.

- The element type specifies what data type each lane holds, such as `int` or `float`.
- The vector shape specifies the total width of the vector in bits.
- The vector species is the unique combination of element type and shape; it determines the lane count and the kind of vectors created.

In Java 26, the Vector API is in its eleventh incubator round under JEP 529. Java 27 continues the twelfth incubator round under JEP 537. The API resides in the `jdk.incubator.vector` module and is not yet a stable Java SE API. Therefore, examples must explicitly enable the module, and the incubator flag must not be confused with `--enable-preview`.

## 1. Vectors consist of lanes with a fixed element type

A vector is a sequence with a fixed number of lanes. Each lane contains a primitive value belonging to the same element type. Lane-wise operations such as addition, multiplication, or comparison apply the corresponding operation to each pair of lanes.

The Vector API currently supports six element types:

| Element type (ETYPE) | Vector class | Size per lane |
|---|---|---:|
| `byte` | `ByteVector` | 8 bit |
| `short` | `ShortVector` | 16 bit |
| `int` | `IntVector` | 32 bit |
| `long` | `LongVector` | 64 bit |
| `float` | `FloatVector` | 32 bit |
| `double` | `DoubleVector` | 64 bit |

There is no vector class for `boolean` or `char`. `VectorMask` uses booleans to represent selected or skipped lanes, but a mask is not a data vector element type.

In generic declarations, type `E` is the boxed wrapper corresponding to the primitive type. For example, `Vector<Integer>` has lanes holding `int` values, rather than each lane being an `Integer` object. The Vector API avoids boxing individual elements when performing vector operations.

## 2. VectorShape represents the total width of a vector

`VectorShape` is an enum selecting a vector format by total bit count. Java 27 provides the following shapes:

| Shape | Total width |
|---|---:|
| `S_64_BIT` | 64 bit |
| `S_128_BIT` | 128 bit |
| `S_256_BIT` | 256 bit |
| `S_512_BIT` | 512 bit |
| `S_Max_BIT` | Largest width supported by the platform |

The name `S_Max_BIT` capitalizes `Max` with an initial capital letter, matching the enum in the API. Shape is not the lane count; it only specifies the vector's total bit capacity.

A specific shape is not necessarily supported or accelerated on every CPU. For example, code selecting a 512-bit vector may not compile into 512-bit vector instructions on a machine supporting only 256 bits; the implementation may use a scalar execution path. Certain type and shape combinations may also be unavailable.

There are two ways to query platform-specific shapes:

- `VectorShape.preferredShape()`: the common preferred shape across lane types. This shape picks the largest possible width that still supports all lane types from `byte` to `double`.
- `VectorShape.largestShapeFor(float.class)`: the largest supported shape for a specific lane type. The largest shape for one type may be wider than the common preferred shape.

For code that needs to run across multiple CPUs, let the platform choose the shape rather than assuming every machine has AVX-512 or another fixed width.

## 3. VectorSpecies combines element type and shape

`VectorSpecies<E>` describes all vectors sharing the same element type and shape. Each ETYPE + shape combination forms a unique species. A species determines:

- The concrete vector type, e.g., `IntVector` or `FloatVector`.
- Total vector width, via `vectorBitSize()`.
- Lane size, via `elementSize()`.
- Lane count, via `length()`.
- Shape, via `vectorShape()`.

In generics, `E` is the wrapper type, but the factory's `elementType` argument must be the primitive type's class mirror: use `float.class`, `int.class`, not `Float.class` or `Integer.class`. `VectorSpecies` is a sealed interface provided by the module; applications should obtain species via vector class constants or factories rather than implementing this interface themselves.

For example, a vector with a 256-bit shape and `int` lanes holds 8 lanes. With the same 256-bit shape and `double` lanes, the vector holds only 4 lanes.

This formula always holds:

\[
\text{VLENGTH} = \frac{\text{vectorBitSize}}{\text{elementSize}}
\]

Where `VLENGTH` is the species' lane count. Total width, lane count, and element type constrain one another; you cannot arbitrarily change one component while ignoring the other two.

### Example lane counts by shape

| Shape | `byte` | `short` | `int` / `float` | `long` / `double` |
|---|---:|---:|---:|---:|
| 64 bit | 8 | 4 | 2 | 1 |
| 128 bit | 16 | 8 | 4 | 2 |
| 256 bit | 32 | 16 | 8 | 4 |
| 512 bit | 64 | 32 | 16 | 8 |

This table is an arithmetic calculation based on each shape's bit capacity. It does not assert that the current CPU has corresponding hardware instructions for every shape.

## 4. Choosing a species suited to the platform

The most common approach is using the preferred species from the corresponding vector class:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class PreferredSpecies {
    static final VectorSpecies<Float> FLOATS =
            FloatVector.SPECIES_PREFERRED;

    static final VectorSpecies<Integer> INTS =
            IntVector.SPECIES_PREFERRED;
}
```

Preferred species for different element types share the same underlying shape. This helps algorithms convert/reinterpret between lane types without accidentally altering total vector size.

Species can also be obtained via factories:

```java
VectorSpecies<Float> preferred =
        VectorSpecies.ofPreferred(float.class);

VectorSpecies<Float> largestForFloat =
        VectorSpecies.ofLargestShape(float.class);
```

`ofPreferred()` selects the common shape preferred by the platform across all lane types. `ofLargestShape()` selects the largest shape specifically for the passed lane type. Using `ofPreferred()` is usually the better choice for general algorithms, especially when reinterpreting vectors across multiple element types.

### Selecting an explicit shape

When an algorithm has a concrete reason to use a fixed width, a species can be created directly:

```java
import jdk.incubator.vector.VectorShape;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Float> floats256 =
        VectorSpecies.of(float.class, VectorShape.S_256_BIT);
```

If the element type and shape combination has no corresponding species, the factory may throw `IllegalArgumentException`. Even if the species is created, do not assume the CPU will accelerate that shape with SIMD instructions. Choose a fixed shape only when the deployment platform is controlled or when you have checks and handling for unsupported cases.

## 5. Reading information from a species

You can inspect lane type, shape, and lane count before processing data:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class SpeciesInfo {
    static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    public static void main(String[] args) {
        System.out.println("Element type: "
                + SPECIES.elementType().getTypeName());
        System.out.println("Shape: " + SPECIES.vectorShape());
        System.out.println("Vector bits: " + SPECIES.vectorBitSize());
        System.out.println("Vector bytes: " + SPECIES.vectorByteSize());
        System.out.println("Element bits: " + SPECIES.elementSize());
        System.out.println("Lane count: " + SPECIES.length());
    }
}
```

For a `FloatVector` species, `elementType()` returns the class mirror of the primitive `float` type; the generic parameter remains `Float`. This is why code can declare `VectorSpecies<Float>` without the actual lane data being boxed.

Other useful methods:

| Method | Meaning |
|---|---|
| `elementType()` | Class mirror of the primitive lane type |
| `elementSize()` | Size of one lane, in bits |
| `length()` | Number of lanes in the species |
| `vectorShape()` | Vector shape |
| `vectorBitSize()` | Total width, in bits |
| `vectorByteSize()` | Total width, in bytes |
| `loopBound(length)` | Largest multiple of the lane count not exceeding the data length |
| `indexInRange(offset, limit)` | Creates a mask selecting lanes whose indices lie within range |

## 6. Changing lane type or shape

A species can be transformed into another species via two methods:

- `withLanes(newType)`: keeps the shape, changes the element type.
- `withShape(newShape)`: keeps the element type, changes the shape.

Example:

```java
VectorSpecies<Float> floats =
        FloatVector.SPECIES_PREFERRED;

// Same shape, change lanes from float to int.
VectorSpecies<Integer> ints =
        floats.withLanes(int.class);

// Same float type, request 256-bit shape.
VectorSpecies<Float> floats256 =
        floats.withShape(VectorShape.S_256_BIT);
```

These methods look up the corresponding species. If the new combination is invalid or unavailable, they may throw `IllegalArgumentException`. Changing a species does not automatically convert data of an existing vector; it only produces a different format descriptor. To convert or reinterpret data, use the vector's conversion/reinterpretation APIs while adhering to lane count, shape, and element type rules.

## 7. Operations require the same species

Lane-wise operations generally require all input vectors to share the same shape and lane count, meaning the same species. For instance, two `FloatVector` vectors of different widths cannot be arbitrarily added lane by lane. Similarly, an `IntVector` and a `FloatVector` do not share the same ETYPE even if they have the same total width.

Compatibility can be checked explicitly with `check()`:

```java
FloatVector a = ...;
FloatVector b = ...;

a.check(b.species());
```

In real code, the simplest practice is to use the same `SPECIES` constant when creating all vectors participating in an operation. This avoids confusion over lane counts and data formats.

A species is metadata describing a vector, not the vector data itself. One species can be used to create many vectors with different lane values sharing the same ETYPE and shape.

## 8. Using species to process arrays of arbitrary length

A practical example is adding two `float` arrays. The preferred species determines how many elements are processed per vector iteration. Trailing elements at the end of the array are processed by a scalar loop:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorArrayAdd {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void add(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int bound = SPECIES.loopBound(a.length);

        for (; i < bound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);

            va.add(vb).intoArray(result, i);
        }

        // Process remaining elements that do not fill a full vector.
        for (; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
    }
}
```

`loopBound()` returns the largest ending position where the element count from the start of the array is a multiple of the lane count. As a result, the vector loop only reads complete data regions. The scalar loop handles the remaining tail without accessing past array bounds.

Another approach is using a mask from `SPECIES.indexInRange(i, length)` to handle the final iteration with vectors too. Masks ensure out-of-bounds lanes are neither read nor written. However, using a mask in every iteration can be less optimal than splitting out a scalar tail on large arrays; measure on real workloads.

Do not compute the loop bound manually assuming the lane count is always a power of two. `S_Max_BIT` can have a platform-dependent width; use `loopBound()` to avoid relying on lane-count assumptions.

Do not assume the width of `S_Max_BIT` is always 128, 256, or 512 bits. The API permits shapes with platform-dependent widths; documentation even mentions a hypothetical 384-bit case. Therefore, bit-mask expressions based on assuming the lane count is a power of two may be wrong on some platforms.

## 9. Performance and portability notes

The Vector API describes computations lane by lane; the JIT compiler decides how to map them to suitable SIMD instructions at runtime. The API has a default scalar execution path when operations cannot be compiled to hardware vector instructions. Thus, code can still run correctly on platforms lacking SIMD without necessarily being faster than scalar code.

Key principles:

- Prefer `SPECIES_PREFERRED` or `VectorSpecies.ofPreferred()` for general algorithms.
- Choose `S_256_BIT` or `S_512_BIT` only with a specific requirement and after testing target CPUs/JDKs.
- Keep species in local variables, parameters, or `static final` fields; the API docs note that storing species in ordinary fields or array elements can incur performance costs.
- `Vector`, `VectorMask`, `VectorShuffle`, and `VectorSpecies` have value-based semantics. Do not rely on identity comparison with `==`; use `equals()` or the corresponding check APIs.
- Use the same species for vectors participating in a lane-wise operation.
- Measure small data, large data, non-full-vector tails, and multiple CPU architectures.
- Do not assume wider vectors are always faster. Shape conversion costs, memory loads/stores, masks, and hardware support all affect results.

The Vector API does not automatically speed up every loop. It best fits arithmetic workloads over large data with lane-independent operations that can reduce branching overhead or exploit SIMD. For tasks bound by memory, I/O, or sequential data dependencies, gains may be modest.

## 10. Incubator status and enabling the module

The Vector API is not a preview feature. It is an incubator module named `jdk.incubator.vector`.

| JDK | JEP | Status |
|---|---|---|
| Java 26 | JEP 529 | Eleventh Incubator |
| Java 27 | JEP 537 | Twelfth Incubator |

JDK 27 continues incubating the Vector API with no significant API changes relative to Java 26. However, incubator status still means the API may change or be removed in a subsequent JDK release. Do not use `--enable-preview` merely to enable the Vector API; add the module instead.

Compile and run with JDK 27:

```bash
javac --add-modules jdk.incubator.vector -d out VectorArrayAdd.java
java --add-modules jdk.incubator.vector -cp out VectorArrayAdd
```

If another preview language/API feature is used concurrently in the same program, enable `--enable-preview` separately for that preview feature. The two mechanisms serve different purposes.

When upgrading from JDK 26 to JDK 27, still re-check the API specification, module path, compiler, and runtime. Do not place an incubator API into a library's long-term public contract unless you accept the cost of revising it when the API changes.

## 11. When to use?

Consider the Vector API when:

- There is a large amount of numeric data of the same type needing the same operation.
- Elements at each position are independent, such as adding, multiplying, clamping, or comparing two arrays.
- The workload is large enough that vector setup costs do not outweigh the benefit.
- The application can control its JDK and accept an incubator module.
- Benchmarks on real deployment CPUs confirm the benefit.

Do not pick the Vector API just to replace a short scalar loop. Start from the algorithm and data, pick the preferred species, handle the tail safely, and then benchmark against equivalent scalar code. If the application requires a long-term stable API and cannot accept incubator changes, do not introduce a direct production dependency on this module yet.

## References

1. [Oracle Java SE 27 API – Vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
2. [Oracle Java SE 27 API – VectorSpecies](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
3. [Oracle Java SE 27 API – VectorShape](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html)
4. [Oracle Java SE 27 API – Package jdk.incubator.vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
5. [Oracle Java SE 26 API – VectorSpecies](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
6. [Oracle Java SE 26 API – VectorShape](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html)
7. [JEP 529 – Vector API (Eleventh Incubator, Java 26)](https://openjdk.org/jeps/529)
8. [JEP 537 – Vector API (Twelfth Incubator, Java 27)](https://openjdk.org/jeps/537)
9. [Oracle – Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)

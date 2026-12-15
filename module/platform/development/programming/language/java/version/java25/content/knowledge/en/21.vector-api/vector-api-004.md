# Tail Handling, Data Alignment, and Preserving Algorithm Correctness

## Lesson Objectives

The **Vector API** allows expressing computations across multiple elements of the same type using a vector composed of lanes. HotSpot can compile these operations into SIMD (Single Instruction, Multiple Data) instructions suitable for the CPU, processing multiple elements in one pass instead of looping element by element with scalar code.

However, real-world data rarely has a length that is an exact multiple of the vector lane count. Arrays can start at arbitrary offsets, native memory regions may have alignment requirements, and an addition or reduction may have specific overflow and rounding rules. Ignoring those conditions can cause the vectorized version to read out of bounds, overwrite data, or yield results different from the scalar algorithm.

This lesson **Tail Handling, Data Alignment, and Preserving Algorithm Correctness** belongs to the **Vector API** chapter of module **JAVA_VERSION_JAVA25**. Its content focuses on three areas: handling trailing elements that do not fill a full vector, organizing offsets/data alignment, and preserving algorithm semantics when migrating from scalar to vector.

After this lesson, you will be able to:

1. Select a `VectorSpecies` suited to the CPU without fixing the lane count.
2. Use `loopBound()` to separate the vector loop from the remainder elements (tail).
3. Use `VectorMask` and `indexInRange()` for safe loads/stores in the final iteration.
4. Compute offsets accurately when data starts at a non-zero position.
5. Distinguish element offsets of arrays from byte offsets of `MemorySegment`.
6. Understand how memory alignment affects performance and when manual alignment is unnecessary.
7. Preserve integer overflow behavior, floating-point rounding, reductions, and inactive lane handling.
8. Control aliasing when inputs and outputs share memory regions.
9. Test lengths, offsets, boundaries, and benchmark scalar/vector on the same workload.

> **Current API status:** The Vector API remains an incubating module in JDK 27 (JEP 537, Twelfth Incubator). JDK 25 introduced JEP 508 (Tenth Incubator), and JDK 26 was JEP 529 (Eleventh Incubator). Examples in this lesson use APIs available in JDK 27; the module may still change or be removed before becoming a stable Java SE API. `--enable-preview` is not needed; the `jdk.incubator.vector` module must be added at compile and run time.

## 1. Vector, lane, and species

A vector holds a fixed number of lanes. Each lane stores a primitive value such as `int`, `long`, `float`, or `double`. Lane-wise operations apply the same calculation to corresponding lanes.

For example, if an `IntVector` has 8 lanes, adding two vectors is equivalent to performing 8 independent `int` additions in the same vector operation.

~~~text
A = [a0, a1, a2, a3, a4, a5, a6, a7]
B = [b0, b1, b2, b3, b4, b5, b6, b7]
             A.add(B)
C = [a0+b0, a1+b1, a2+b2, a3+b3,
     a4+b4, a5+b5, a6+b6, a7+b7]
~~~

The lane count is not a universal constant. It depends on the element type and vector shape. For instance, a 256-bit vector holds 8 `int` lanes, but only 4 `long` lanes.

### 1.1. Using preferred species

Each vector type provides `SPECIES_PREFERRED`. This is the species whose size is best suited to the current platform as chosen by the runtime.

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Integer> INT_SPECIES =
        IntVector.SPECIES_PREFERRED;

static final VectorSpecies<Float> FLOAT_SPECIES =
        FloatVector.SPECIES_PREFERRED;
~~~

You can inspect its properties:

~~~java
System.out.println(INT_SPECIES.vectorBitSize());
System.out.println(INT_SPECIES.vectorByteSize());
System.out.println(INT_SPECIES.length());
System.out.println(INT_SPECIES.vectorShape());
~~~

- `vectorBitSize()`: vector size in bits.
- `vectorByteSize()`: vector size in bytes.
- `length()`: lane count.
- `vectorShape()`: corresponding shape.

**Do not hard-code** lane counts such as 4, 8, or 16 in general algorithms. Nor should you replace `loopBound()` with bit masks like `length & ~(lanes - 1)`; never assume every vector species has a power-of-two lane count.

### 1.2. Incubator API does not guarantee SIMD instructions are always emitted

The Vector API is designed so the runtime can compile vector operations into appropriate hardware instructions when possible. If a shape is unsupported by the CPU or the runtime cannot emit optimal vector instructions, a scalar implementation may be used.

This has two consequences:

- Code must still be correct on platforms lacking dedicated SIMD.
- Using the Vector API does not automatically mean faster execution than scalar code.

Prefer preferred species so code adapts to the platform. Choose a fixed shape only when there is a concrete reason and after benchmarking across all deployment platforms.

## 2. Where do remainder elements appear?

Suppose an algorithm processes 19 elements and the current species has 8 lanes:

- The first vector processes elements 0–7.
- The second vector processes elements 8–15.
- 3 elements remain: 16–18.

These last three elements are called the **tail** or remainder elements of the vector loop.

~~~text
Array with 19 elements:

[ 0  1  2  3  4  5  6  7 ] [ 8  9 10 11 12 13 14 15 ] [16 17 18]
  -------- vector 1 --------   -------- vector 2 --------    -- tail --
~~~

You must not load a full vector at offset 16 if the array only has 19 elements. That vector requires 8 lanes, whereas only 3 valid elements remain. Two common handling strategies exist:

1. Use `loopBound()` to run only full vectors, then process the tail with a scalar loop.
2. Use `VectorMask` to load/store only valid lanes in the final vector.

Both approaches are correct provided offsets, masks, and array bounds are calculated accurately.

## 3. Approach 1: loopBound and scalar tail

`VectorSpecies.loopBound(length)` returns the largest multiple of the lane count that does not exceed `length`.

If:

- `length = 19`
- `species.length() = 8`

then:

- `loopBound(19) = 16`
- The vector loop processes indices 0–15.
- The scalar tail processes indices 16–18.

### 3.1. Example: adding two int arrays

~~~java
import java.util.Objects;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorAdd {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    public static void add(
            int[] a, int aOffset,
            int[] b, int bOffset,
            int[] out, int outOffset,
            int count) {

        Objects.checkFromIndexSize(aOffset, count, a.length);
        Objects.checkFromIndexSize(bOffset, count, b.length);
        Objects.checkFromIndexSize(outOffset, count, out.length);

        int bound = SPECIES.loopBound(count);
        int i = 0;

        // Only process blocks that have full SPECIES.length() elements.
        for (; i < bound; i += SPECIES.length()) {
            IntVector va = IntVector.fromArray(
                    SPECIES, a, aOffset + i);
            IntVector vb = IntVector.fromArray(
                    SPECIES, b, bOffset + i);

            va.add(vb).intoArray(out, outOffset + i);
        }

        // Process remainder elements with scalar code.
        for (; i < count; i++) {
            out[outOffset + i] =
                    a[aOffset + i] + b[bOffset + i];
        }
    }
}
~~~

Points to maintain:

- `count` is the number of elements to process, not necessarily the full length of the array.
- `aOffset`, `bOffset`, `outOffset` are **element** offsets, not byte offsets.
- `loopBound(count)` computes how many input elements can be processed in full vector blocks.
- The tail starts at `i = bound`, not at `bound + 1`.
- All input/output ranges are validated upfront via `Objects.checkFromIndexSize`.

### 3.2. Example: summing with a long accumulator

When summing many `int` values, use a `long` accumulator to avoid `int` overflow during accumulation. `IntVector.reduceLanesToLong(ADD)` returns the reduction result as a `long`.

~~~java
import static jdk.incubator.vector.VectorOperators.ADD;

import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorSum {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    public static long sum(int[] values) {
        int bound = SPECIES.loopBound(values.length);
        int i = 0;
        long total = 0L;

        for (; i < bound; i += SPECIES.length()) {
            IntVector vector =
                    IntVector.fromArray(SPECIES, values, i);

            total += vector.reduceLanesToLong(ADD);
        }

        for (; i < values.length; i++) {
            total += values[i];
        }

        return total;
    }
}
~~~

The result is equivalent to adding `int` elements into a `long` variable in scalar order, provided the final sum stays within `long` range. If the sum can exceed `Long.MAX_VALUE` or drop below `Long.MIN_VALUE`, even a `long` accumulator can overflow; you must define the data range or use a different arithmetic strategy.

### 3.3. When to choose a scalar tail?

A scalar tail is typically easier to read, debug, and avoids executing masked operations in every loop iteration. It is a good default starting choice:

- The vector loop runs only on full blocks.
- The tail is always smaller than a single vector.
- No extra mask logic is needed.
- Easy to compare against a scalar reference implementation.

However, if the algorithm needs to process data across regions of varying lengths or if you want a single unified loop, a masked loop may be more convenient.

## 4. Approach 2: masked load/store for the tail

`VectorSpecies.indexInRange(offset, limit)` builds a mask enabling only lanes with indices:

\[
offset + laneIndex \in [0, limit - 1]
\]

Lanes outside the range are disabled.

~~~java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public final class MaskedVectorAdd {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    public static void add(
            int[] a, int aOffset,
            int[] b, int bOffset,
            int[] out, int outOffset,
            int count) {

        Objects.checkFromIndexSize(aOffset, count, a.length);
        Objects.checkFromIndexSize(bOffset, count, b.length);
        Objects.checkFromIndexSize(outOffset, count, out.length);

        for (int i = 0; i < count; i += SPECIES.length()) {
            VectorMask<Integer> mask =
                    SPECIES.indexInRange(i, count);

            IntVector va = IntVector.fromArray(
                    SPECIES, a, aOffset + i, mask);
            IntVector vb = IntVector.fromArray(
                    SPECIES, b, bOffset + i, mask);

            va.add(vb).intoArray(out, outOffset + i, mask);
        }
    }
}
~~~

In this example:

- The mask for a full block has all lanes enabled.
- The mask for the last block enables only lanes still within `count`.
- `fromArray(..., mask)` does not read elements corresponding to disabled lanes; those lanes are initialized to the primitive type's default value, here 0.
- `intoArray(..., mask)` writes only enabled lanes; output elements in disabled lanes remain untouched.

### 4.1. Why is masked store critical?

Suppose the output has 19 elements and the last vector only has 3 valid lanes. Writing a full 8-lane vector without a mask could overwrite elements past index 18 or throw an exception.

A masked store writes only the 3 valid lanes. This protects:

- The end of the array.
- Data located after the specified output slice.
- Other elements when the output is a subrange inside a larger array.

Do not use a mask only during the load step and forget the mask on the store step. Both operations have their own bounds; ensure both obey the same data boundaries.

### 4.2. Masks do not automatically validate all arrays

In the example above, `count` and offsets are checked upfront. The mask is computed based on the logical number of elements to process. If arrays have different lengths or offsets, each region must be validated independently.

For instance, if `a` has 10 elements left while `b` has only 6, a mask sized for `a` will not protect the load from `b`. Validate all three regions or intersect masks of the valid conditions.

## 5. Choosing scalar tail or masked loop?

| Criterion | `loopBound()` + scalar tail | Masked loop |
|---|---|---|
| Number of loops | Separate vector loop and scalar loop | Single loop |
| Load/store | Unmasked in full vector blocks | Uses mask across all iterations |
| Readability | Clear for linear algorithms | Concise when multiple regions have bounds |
| Performance | Usually a good starting point for long arrays | May incur extra mask cost on full iterations |
| Tail | Scalar | Masked vector |
| Testing | Test vector loop and tail | Test full mask, partial mask, and empty mask |

Neither option is always faster. The Oracle API documentation demonstrates both approaches and notes that a masked loop can be less optimal on large arrays because the mask is applied on every iteration, even when all lanes are valid.

Benchmark on real workloads before deciding.

## 6. Offsets and data boundaries

A common mistake is using the logical offset of one data region as the offset for another region.

Suppose:

- Input A starts at index 10.
- Input B starts at index 20.
- Output starts at index 4.
- 19 elements need to be processed.

In each vector block, lane 0 must correspond to:

| Array | Index of lane 0 |
|---|---:|
| A | `10 + i` |
| B | `20 + i` |
| Output | `4 + i` |

Lane 1 corresponds to the index incremented by 1 in each respective array.

~~~text
Logical position:   0  1  2  3  4 ... 18
A physical index:  10 11 12 13 14 ... 28
B physical index:  20 21 22 23 24 ... 38
Out index:          4  5  6  7  8 ... 22
~~~

Do not reuse a single shared offset across all three arrays unless they truly start at the same position.

### 6.1. Validate data ranges before vectorizing

For every array, ensure:

\[
0 \le offset,\quad 0 \le count,\quad offset + count \le array.length
\]

In Java, `Objects.checkFromIndexSize(offset, count, length)` is a clean check that avoids hand-written addition that could overflow.

If an API accepts multiple input/output regions, check each region separately before entering the vector loop. Do not rely on masks to replace input data contract validation.

### 6.2. Do not confuse array offsets with MemorySegment offsets

| API | Offset unit |
|---|---|
| `IntVector.fromArray(..., int[] array, int offset)` | Number of `int` elements |
| `FloatVector.fromArray(..., float[] array, int offset)` | Number of `float` elements |
| `IntVector.fromMemorySegment(..., long offset, ByteOrder)` | Bytes |
| `FloatVector.fromMemorySegment(..., long offset, ByteOrder)` | Bytes |

For example, the 5th `int` element lies at byte offset 20 if the segment starts directly at the beginning of the int sequence:

\[
5 \times Integer.BYTES = 20
\]

With `MemorySegment`, use `long` for byte offsets and validate size multiplications/conversions before accessing memory.

## 7. Data alignment and performance

Alignment describes whether a data address sits on a byte boundary matching an access requirement. On a CPU, alignment can influence which load/store instructions are emitted, memory access counts, and cache behavior.

Two issues must be separated:

- **Correctness:** valid offset, right unit, within bounds, and correct byte order.
- **Performance:** whether the starting address is favorable for vector loads/stores and cache lines.

Do not turn alignment into a self-imposed requirement if the API does not require it. For arrays, the Vector API takes element offsets; the runtime handles emitting appropriate loads/stores. An offset that is not a multiple of the vector width can still be valid if within bounds. The performance of aligned versus unaligned accesses should be measured on the target CPU.

### 7.1. Why shouldn't you assume vector width?

For example, `IntVector.SPECIES_PREFERRED` can choose different shapes depending on CPU/JDK. A species' lane count is not a global constant.

Do not write:

~~~java
// Don't do this: assumes every CPU processes 8 int lanes.
for (int i = 0; i < values.length; i += 8) {
    // ...
}
~~~

Use:

~~~java
for (int i = 0; i < SPECIES.loopBound(values.length);
     i += SPECIES.length()) {
    // ...
}
~~~

Similarly, do not use `length & ~(lanes - 1)` without guaranteeing `lanes` is a power of two. `loopBound()` already encodes this rule per species.

### 7.2. Using MemorySegment when memory region control is needed

The Vector API supports loads/stores on `MemorySegment` with explicit byte offsets and `ByteOrder`. The Foreign Function & Memory API (FFM) has been a stable Java SE API since JDK 22; the Vector API remains a separate incubator module.

Example allocating a 64-byte aligned native memory region:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

try (Arena arena = Arena.ofConfined()) {
    int count = values.length;
    long byteSize = (long) count * Integer.BYTES;

    MemorySegment input = arena.allocate(byteSize, 64);
    MemorySegment output = arena.allocate(byteSize, 64);

    for (int i = 0; i < count; i++) {
        input.setAtIndex(ValueLayout.JAVA_INT, i, values[i]);
    }

    int bound = SPECIES.loopBound(count);
    int i = 0;

    for (; i < bound; i += SPECIES.length()) {
        long byteOffset = (long) i * Integer.BYTES;

        IntVector vector = IntVector.fromMemorySegment(
                SPECIES, input, byteOffset, ByteOrder.nativeOrder());

        vector.mul(2).intoMemorySegment(
                output, byteOffset, ByteOrder.nativeOrder());
    }

    for (; i < count; i++) {
        int value = input.getAtIndex(ValueLayout.JAVA_INT, i);
        output.setAtIndex(ValueLayout.JAVA_INT, i, value * 2);
    }
}
~~~

In this example:

- `Arena.allocate(byteSize, 64)` requests a native region with 64-byte alignment.
- `byteOffset` is computed from the logical index multiplied by `Integer.BYTES`.
- `ByteOrder.nativeOrder()` is generally advantageous for performance when data shares the CPU's byte order.
- `Arena.ofConfined()` restricts segment access to the owning thread and automatically frees native memory when the arena closes.

The 64-byte value is merely an alignment example. Do not treat it as a mandatory vector width or cache-line size across all CPUs.

### 7.3. Byte order is part of correctness

If data is read from a file/network in big-endian while the CPU is little-endian, do not arbitrarily switch to `ByteOrder.nativeOrder()` when the goal is decoding the original data format.

Use the byte order matching the format:

~~~java
IntVector vector = IntVector.fromMemorySegment(
        SPECIES,
        segment,
        byteOffset,
        ByteOrder.BIG_ENDIAN
);
~~~

Choosing the wrong byte order produces different values even when offsets and bounds are valid.

### 7.4. Masked access on MemorySegment

If the segment has less than one full vector at the end, use the mask-accepting overload:

~~~java
for (int i = 0; i < count; i += SPECIES.length()) {
    VectorMask<Integer> mask = SPECIES.indexInRange(i, count);
    long byteOffset = (long) i * Integer.BYTES;

    IntVector vector = IntVector.fromMemorySegment(
            SPECIES,
            segment,
            byteOffset,
            ByteOrder.nativeOrder(),
            mask
    );

    vector.mul(2).intoMemorySegment(
            outputSegment,
            byteOffset,
            ByteOrder.nativeOrder(),
            mask
    );
}
~~~

Only lanes enabled in the mask are read/written. You must still ensure the segment is alive, the thread has scope permission to access it, and the byte offset stays within segment bounds.

### 7.5. Alignment does not replace bounds checks

An aligned address can still lie outside valid memory. Conversely, an unaligned offset can still lie within a valid region and be supported by the API.

Before loading/storing:

- Check `byteOffset` is non-negative.
- Check the number of bytes to read/write.
- Use a mask for the tail.
- Choose the proper `ByteOrder`.
- Ensure the `MemorySegment` has not been closed.
- Respect the arena's thread ownership.

## 8. Preserving correctness when vectorizing integers

Vector operations are defined in terms of the corresponding scalar operation per lane. However, an algorithm may rely on properties that vector code must preserve.

### 8.1. Overflow of int and long

`int` addition in Java has wrap-around behavior on overflow. For example:

~~~java
int scalar = Integer.MAX_VALUE + 1;
~~~

The result is `Integer.MIN_VALUE`. Lane-wise addition of `IntVector` follows the same `int` arithmetic semantics.

If the scalar algorithm relies on wrap-around, vectorization should not silently switch to saturating addition or a different accumulator.

Conversely, if business logic requires detecting overflow:

- `IntVector.add()` does not replace `Math.addExact()`.
- Overflow conditions must be checked using appropriate logic.
- Or keep overflow checks on the scalar path.
- Never drop checks simply because the vector path is faster.

### 8.2. Reduction and accumulators

When computing a sum, pick the right accumulator type. For example:

- Summing `int` with `int` semantics: wrap-around is acceptable.
- Summing `int` values where the result requires `long`: use a reduction returning `long` and accumulate the tail into `long`.
- Sums that can exceed `long` limits: need a different arithmetic strategy, such as overflow checks or arbitrary-precision numeric types.

If using masked reductions, pass the mask into the reduction so only valid lanes are combined. This is even more critical for `MIN`, `MAX`, `AND`, or reductions where the default lane value is not the identity element.

## 9. Preserving correctness with floating-point

Floating-point is where the greatest caution is needed when altering evaluation order.

### 9.1. Addition is not associative like mathematical real numbers

In real arithmetic:

\[
(a+b)+c = a+(b+c)
\]

With `float`/`double`, however, each addition can round. Therefore:

\[
(a+b)+c \ne a+(b+c)
\]

for certain specific values.

Vector reduction can sum lanes in a different order than a scalar loop. Results can differ by a few bits even though both strictly follow floating-point arithmetic.

If the application needs results close within an allowable error, define a tolerance and test it. If bit-for-bit reproducibility is required, do not assume vector reduction equals sequential scalar addition.

### 9.2. FMA can change results

Fused multiply-add computes:

\[
a \times b + c
\]

with a single rounding instead of rounding after multiplication and then rounding again after addition. The Vector API provides an explicit `fma()` operation.

If the scalar algorithm writes:

~~~java
float result = a * b + c;
~~~

and requires preserving the exact rounding sequence of multiply followed by add, do not arbitrarily switch to `fma()` when vectorizing.

~~~java
FloatVector result = va.mul(vb).add(vc);
~~~

Only use:

~~~java
FloatVector result = va.fma(vb, vc);
~~~

when the algorithm accepts fused multiply-add semantics and has been tested for required error/precision.

### 9.3. NaN, infinity, and signed zero

The Vector API applies floating-point operations with per-lane semantics. Even so, when changing reduction order or using FMA, outcomes involving NaN, infinity, `+0.0`, and `-0.0` may differ from the scalar path.

If these values appear in the data:

- Write dedicated tests for NaN and infinity.
- Check signed zero if the sign of zero carries meaning.
- Do not compare NaN with `==`; use `Float.isNaN` or `Double.isNaN`.
- Verify results after reductions, min/max, and conversions.
- Define a clear policy for NaN before optimizing.

## 10. Inactive lanes and default values

During a masked load, disabled lanes are assigned the primitive type's default value:

- `int`: 0
- `long`: 0L
- `float`: +0.0f
- `double`: +0.0d

This is convenient for many element-wise operations, but not always safe if that vector is used for a reduction.

For example:

- Addition: 0 is the identity, though a masked reduction should still be used to make valid lanes explicit.
- Multiplication: 0 is not the identity.
- Min: 0 can corrupt the result if all valid values are positive.
- Max: 0 can corrupt the result if all valid values are negative.

If only storing element-wise results, a masked store ensures disabled lanes do not write to the array. If performing a reduction or shuffle after a masked load, ensure invalid lanes are excluded.

## 11. Aliasing between input and output

If input and output are distinct arrays or the same array at the same offset, vectorization usually preserves ordering easily. However, when regions overlap with shifted offsets, writing one vector can overwrite data that the next vector still needs to read.

Example:

~~~text
Input:  a[0..99]
Output: a[1..100]
~~~

If the vector loop processes the first block and writes to `a[1..VLENGTH]`, it can overwrite part of the next block's input.

Before vectorizing, define the aliasing contract:

| Case | Handling |
|---|---|
| Input/output are distinct arrays | Safe if ranges are valid |
| Same array, same offset | Can process in-place if each block loads all inputs before storing |
| Same array, output follows input | Risk of overwriting unread input elements |
| Same array, output precedes input | Requires analyzing processing direction and block boundaries |
| Multiple overlapping inputs at different offsets | Must determine read/write order or use a temporary buffer |

If the API does not clearly define overlap behavior, reject overlapping regions or copy inputs to a separate buffer. Do not rely on a specific SIMD implementation to infer that load/store order always matches a scalar loop.

## 12. Comprehensive example: affine transform with tail

Problem:

\[
out[i] = \alpha \times x[i] + \beta \times y[i]
\]

The goal is to process sub-arrays with individual offsets using the preferred species, a full vector loop, and a scalar tail.

~~~java
import java.util.Objects;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorAffine {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    public static void transform(
            float[] x, int xOffset,
            float[] y, int yOffset,
            float[] out, int outOffset,
            int count,
            float alpha,
            float beta) {

        Objects.checkFromIndexSize(xOffset, count, x.length);
        Objects.checkFromIndexSize(yOffset, count, y.length);
        Objects.checkFromIndexSize(outOffset, count, out.length);

        int bound = SPECIES.loopBound(count);
        int i = 0;

        for (; i < bound; i += SPECIES.length()) {
            FloatVector vx = FloatVector.fromArray(
                    SPECIES, x, xOffset + i);
            FloatVector vy = FloatVector.fromArray(
                    SPECIES, y, yOffset + i);

            FloatVector result =
                    vx.mul(alpha).add(vy.mul(beta));

            result.intoArray(out, outOffset + i);
        }

        for (; i < count; i++) {
            out[outOffset + i] =
                    alpha * x[xOffset + i]
                    + beta * y[yOffset + i];
        }
    }
}
~~~

The code keeps multiplication and addition separate instead of proactively switching to `fma()`. Even so, if the algorithm has strict reproducibility requirements, test across target CPUs/JDKs and define domain tolerances.

If input/output regions can overlap with shifted offsets, add overlap checks or a temporary buffer before using this method.

## 13. Testing tails and boundaries

A vectorized method must be tested with multiple lengths, especially around multiples of the lane count.

If a species has 8 lanes, key lengths include:

| Length | Case to test |
|---:|---|
| 0 | No elements |
| 1 | Smaller than one vector |
| 7 | One lane short of a vector |
| 8 | Exactly one vector |
| 9 | One vector plus one remainder element |
| 15 | One vector and nearly a full second vector |
| 16 | Exactly two vectors |
| 17 | Two vectors plus one remainder element |
| 31 | Nearly four vectors |
| 32 | Exactly four vectors |
| 33 | Four vectors plus one remainder element |

Do not assume the species has 8 lanes in tests. Generate test lengths based on `SPECIES.length()`:

~~~java
int lanes = SPECIES.length();

int[] lengths = {
        0,
        1,
        Math.max(0, lanes - 1),
        lanes,
        lanes + 1,
        2 * lanes - 1,
        2 * lanes,
        2 * lanes + 1
};
~~~

### 13.1. Comparing against a scalar reference

For each test:

1. Create deterministic inputs or use a fixed random seed.
2. Run the scalar implementation.
3. Run the vector implementation.
4. Compare the entire output.
5. Verify elements outside the output range were not modified.
6. Repeat with non-zero offsets.
7. Repeat with lengths smaller than, equal to, and larger than the lane count.

For `int` and `long`, you can compare every element exactly if both implementations share the same overflow semantics. For `float`/`double`, define an absolute, relative, or ULP comparison policy suited to the algorithm.

### 13.2. Boundary values to include

- `Integer.MIN_VALUE`, `Integer.MAX_VALUE`.
- Negative numbers, 0, and positive numbers.
- `Float.MIN_VALUE`, `Float.MAX_VALUE`.
- `NaN`, `+Infinity`, `-Infinity`.
- `+0.0`, `-0.0`.
- Start-of-array offset, mid-array offset, and near-end offset.
- Input/output ranges fitting flush against the end of the array.
- MemorySegment with exact byte size, one lane short, or with a remainder.

## 14. Benchmarking to determine whether alignment is worth optimizing

Do not conclude vectorized code is faster simply because each iteration processes multiple lanes. Benchmark scalar and vector on the same JDK, CPU, and workload.

Factors to hold constant:

- JDK vendor, version, and build.
- CPU architecture and supported instruction sets.
- Data size.
- Heap, GC, and JVM options.
- Warm-up and measurement counts.
- Aligned/unaligned data.
- Tail ratio relative to full elements.
- Cache state and memory bandwidth.

### 14.1. Benchmarking individual cases

| Case | Purpose |
|---|---|
| Scalar baseline | Measure reference implementation |
| Vector full blocks | Measure throughput with no tail |
| Vector + scalar tail | Measure overhead of remainder handling |
| Masked vector loop | Measure mask overhead across all iterations |
| Aligned memory segment | Measure access with intentional base alignment |
| Unaligned offset | Measure impact of offsets off vector boundaries |
| Small data | Check if setup overhead outweighs SIMD gains |
| Large data | Check memory bandwidth limits |

Use JMH or an equivalent benchmark harness to avoid measurement errors caused by JIT warm-up, dead-code elimination, or overly simplistic hand-written benchmark loops. Return or consume results so computations are not eliminated.

### 14.2. Measuring multiple sizes

Vectorization can have overhead on small datasets. Measure:

- Smaller than one vector.
- A few vectors.
- Several thousand elements.
- Millions of elements.
- Datasets close to production size.

If the workload consists of many very short arrays, scalar code may be faster by avoiding vector path setup. A size threshold based on benchmarks can be used to choose between the scalar or vector path.

### 14.3. Inspecting generated code when needed

If benchmarks show the Vector API gives no speedup:

- Verify the JDK includes the `jdk.incubator.vector` module.
- Verify the CPU supports the appropriate shape/ISA.
- Use preferred species.
- Check whether the method was JIT-compiled.
- Check whether the loop is blocked by bounds checks, aliasing, or non-inlined method calls.
- Use platform-appropriate assembly/JIT analysis tools if needed.

Do not use benchmark results from a different CPU to claim production performance.

## 15. Compiling and running the Vector API

The Vector API is an incubator module, not a preview language feature. Therefore, do not use `--enable-preview` to enable it.

### 15.1. Using current JDK 27

~~~bash
javac --release 27 --add-modules jdk.incubator.vector \
      -d out VectorAffine.java

java --add-modules jdk.incubator.vector \
     -cp out VectorAffine
~~~

### 15.2. Using JDK 25

JDK 25 includes Vector API Tenth Incubator under JEP 508:

~~~bash
javac --release 25 --add-modules jdk.incubator.vector \
      -d out VectorAffine.java

java --add-modules jdk.incubator.vector \
     -cp out VectorAffine
~~~

### 15.3. If using module-info.java

The application module must declare:

~~~java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
~~~

When running a modular application, ensure the incubator module is resolved in the runtime image and module path. For classpath applications, use `--add-modules jdk.incubator.vector`.

### 15.4. Incubator milestones

| JDK | JEP | Status |
|---|---|---|
| JDK 16 | JEP 338 | First Incubator |
| JDK 17–24 | JEP 414, 417, 426, 438, 448, 460, 469, 489 | Subsequent incubator rounds |
| JDK 25 | JEP 508 | Tenth Incubator |
| JDK 26 | JEP 529 | Eleventh Incubator |
| JDK 27 | JEP 537 | Twelfth Incubator |

The Vector API continues in incubation in JDK 27. Therefore, when upgrading JDKs, recompile, re-run correctness tests, and re-benchmark. Do not treat incubator-dependent binaries/sources as a long-term compatibility contract like permanent Java SE APIs.

## 16. Common mistakes

| Symptom | Cause | Fix |
|---|---|---|
| `IndexOutOfBoundsException` on last vector | Full-vector load/store when insufficient lanes remain | Use `loopBound()` + scalar tail or a mask |
| Trailing output overwritten | Store without a mask | Use masked `intoArray` or scalar tail |
| Incorrect results with non-zero offset | Reusing one offset for all arrays | Use separate offsets per region |
| Bug appears only when length is not divisible by lane count | Tail unhandled | Check `bound`, mask, and scalar loop |
| Sum differs from scalar | Reduction changes addition order or overflows in a different type | Specify accumulator and tolerance |
| Float result differs by a few ULPs | Reassociation, FMA, or rounding | Check operation order and error policy |
| Native data has byte-swapped values | Wrong `ByteOrder` selected | Use byte order matching source format |
| MemorySegment throws scope/thread error | Arena closed or confined segment accessed from another thread | Manage lifetime and thread ownership |
| SIMD is no faster than scalar | CPU lacks shape support, small data, or memory-bound | Benchmark and use preferred species |
| Wrong results when input/output share array | Shifted overlapping regions overwrite unread data | Define aliasing contract or use temporary buffer |
| Compile fails to find vector package | Incubator module not added | Use `--add-modules jdk.incubator.vector` |
| Adding `--enable-preview` still fails to find module | Vector API is an incubator module, not a preview feature | Use `--add-modules` |
| Old snippet fails to compile on newer JDK | Incubator API changed | Read Javadoc for the exact release and migrate |

## 17. Acceptance test matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| V1 | Empty array | No load/store, returns valid result |
| V2 | Array shorter than one vector | Tail fully processed |
| V3 | Length equal to one vector | One vector operation, no tail |
| V4 | Length is a multiple of lane count | No out-of-bounds reads |
| V5 | Length has partial tail | All remainder elements processed properly |
| V6 | Non-zero input offset | Reads exact range |
| V7 | Non-zero output offset | Writes only exact output range |
| V8 | Masked load at array end | Out-of-range lanes not read |
| V9 | Masked store at array end | Out-of-range lanes not written |
| V10 | Integer boundary values | Overflow matches scalar semantics |
| V11 | Floating NaN/infinity/signed zero | Result follows defined policy |
| V12 | Float reduction | Error stays within tolerance |
| V13 | Aligned native MemorySegment | Loads/stores with proper byte order |
| V14 | MemorySegment offset off vector boundary | No bounds error, accurate data |
| V15 | Masked MemorySegment tail | Only valid lanes accessed |
| V16 | Closed segment | Runtime rejects access |
| V17 | Confined segment from another thread | Runtime rejects access |
| V18 | Input/output same range | Correct in-place result |
| V19 | Shifted overlapping input/output | Obeys overlap contract or is rejected |
| V20 | Scalar vs vector benchmark | Reproducible latency/throughput figures recorded |

## 18. Comprehensive lab exercise

You have a sensor data processing pipeline. Two arrays `temperature` and `calibration` hold `float` values; the result must compute:

\[
result[i] = temperature[i] \times scale + calibration[i]
\]

Data may begin at non-zero offsets and the element count is not fixed.

Tasks:

1. Write a scalar implementation as the reference.
2. Write a vector implementation using `FloatVector.SPECIES_PREFERRED`.
3. Use `loopBound(count)` to handle vector blocks and the scalar tail.
4. Write a masked loop version using `indexInRange()`.
5. Test lengths 0, 1, lanes−1, lanes, lanes+1, 2×lanes−1, 2×lanes, and 2×lanes+1.
6. Test non-zero offsets for both inputs and output.
7. Test data containing NaN, infinity, signed zero, and values near limits.
8. Compare vector/scalar using an appropriate tolerance.
9. Experiment with a native `MemorySegment` having 64-byte alignment and explicit byte order.
10. Verify masked tails on segments and arena lifetimes.
11. Benchmark scalar, vector-tail, and masked vector with JMH.
12. Write an engineering decision: when to use the scalar path, when to use the vector path, and platform limitations.

**Deliverables:** scalar/vector source code, test matrix V1–V20, correctness results, JMH report, JDK/module configuration, and notes on alignment/byte order.

## 19. Checklist when introducing the Vector API into an algorithm

- Verify the incubator status of the exact target JDK.
- Use `SPECIES_PREFERRED` for general algorithms.
- Do not hard-code lane counts or assume lane counts are powers of two.
- Use `loopBound()` or masks for the tail.
- Validate offset and count for every input/output range.
- Use masked stores when only part of a vector's lanes are valid.
- Do not let default lane values corrupt reductions.
- Analyze overflow and accumulator types.
- Define floating-point, FMA, and reduction-order policies.
- Check aliasing between inputs and outputs.
- Distinguish array element offsets from MemorySegment byte offsets.
- Choose byte order according to the data format.
- Manage arena lifetimes and thread ownership.
- Measure aligned/unaligned access instead of assuming.
- Benchmark on the target CPU/JDK and maintain a scalar baseline.
- Compile with `--add-modules jdk.incubator.vector`; do not confuse with preview flags.
- Re-run correctness and performance tests when upgrading JDKs.

## Official references

- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): status of the Vector API in JDK 27.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms JEP 537 is the Twelfth Incubator.
- [Oracle Java SE 27 — Package jdk.incubator.vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): lane-wise operations, masked operations, species, tail loops, and performance notes.
- [Oracle Java SE 27 — VectorSpecies](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): `SPECIES_PREFERRED`, `length()`, `loopBound()`, `indexInRange()`.
- [Oracle Java SE 27 — IntVector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html): masked array/memory-segment loads and stores, reductions, and lane operations.
- [Oracle Java SE 27 — Vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): vector shapes, lane semantics, conversions, reductions, and cross-lane operations.
- [Oracle Java SE 27 — VectorMask](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html): mask semantics and lane operations.
- [Oracle Java SE 27 — Arena](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): allocating native MemorySegments with byte alignment and lifetime management.
- [Oracle Java SE 27 — MemorySegment](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html): bounds, byte layouts, scopes, and memory access.
- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): incubator round in JDK 26.
- [JEP 508 — Vector API (Tenth Incubator)](https://openjdk.org/jeps/508): incubator round in JDK 25.
- [Oracle Java SE 25 — Package jdk.incubator.vector](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): Vector API provided in JDK 25.
- [JEP 11 — Incubator Modules](https://openjdk.org/jeps/11): purpose and lifecycle of incubator modules.
